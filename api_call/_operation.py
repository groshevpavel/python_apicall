"""Operation settings and execution from captured input to result."""

from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass, field

import httpx

from . import _messages
from ._graphql import (
    GRAPHQL_HEADERS,
    PayloadProvider,
    check_headers,
    make_payload,
    parse_graphql,
)
from ._processors import Pipeline, process
from ._response import encode_json
from ._retry import Retry
from ._transport import Transport
from ._types import UNSET, Auth, Content, RequestSpec, Timeout, Unset
from .utils import copy_timeout, render_path


@dataclass(slots=True)
class Reservation:
    """
    Track whether a call or shared stream has been consumed.
    """

    used: bool = False


def copy_part(part: object) -> object:
    """
    Copy mutable multipart headers and keep the original file.
    """

    if isinstance(part, tuple) and len(part) == 4:
        return (*part[:3], deepcopy(x=part[3]))

    return part


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
    repr=False,
)
class Inputs:
    """
    A snapshot of one branch. The caller retains ownership of streams.
    """

    short: bool = False
    path: dict[str, object] = field(default_factory=dict)
    params: dict[str, object] = field(default_factory=dict)
    fields: dict[str, object] | None = None
    headers: httpx.Headers = field(default_factory=httpx.Headers)
    auth: Auth | Unset = UNSET
    timeout: Timeout | Unset = UNSET
    retry: Retry | Unset = UNSET
    json: object = UNSET
    data: dict[str, object] | None = None
    files: dict[str, object] | None = None
    content: Content | None = None
    resources: tuple[Reservation, ...] = ()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
    repr=False,
)
class Operation:
    """
    Bind an operation to its transport and processors.
    """

    transport: Transport
    method: str
    path: str
    placeholders: frozenset[str]
    headers: httpx.Headers
    auth: Auth
    timeout: Timeout
    retry: Retry
    before: Pipeline
    after: Pipeline
    document: str | None = None
    operation_name: str | None = None
    build: Callable[..., PayloadProvider] | None = None

    @property
    def graphql(self) -> bool:
        """
        Determine the protocol from the document or builder.
        """

        return self.document is not None or self.build is not None

    @property
    def json_shortcut(self) -> bool:
        """
        Check whether extra REST fields belong in the JSON body.
        """

        return self.method in {"POST", "PUT", "PATCH"} and not self.graphql

    def shortcut(
        self,
        fields: dict[str, object],
        /,
    ) -> Inputs:
        """
        Capture keyword arguments for a deferred call.
        """

        values = deepcopy(x=fields)
        if self.graphql:
            return Inputs(
                short=True,
                fields=values or None,
            )

        path: dict[str, object] = {}
        for key in self.placeholders:
            if key in values:
                path[key] = values.pop(key)

        return Inputs(
            short=True,
            path=path,
            params={} if self.json_shortcut else values,
            json=values if self.json_shortcut else UNSET,
        )

    def _request(
        self,
        inputs: Inputs,
        /,
    ) -> RequestSpec:
        """
        Isolate request data before passing it to application code.
        """

        headers = self.headers.copy()
        headers.update(headers=inputs.headers)
        payload = deepcopy(x=inputs.json)
        if self.graphql:
            check_headers(
                headers=inputs.headers,
                required=False,
            )
            headers.update(headers=GRAPHQL_HEADERS)
            payload = make_payload(
                document=self.document,
                operation_name=self.operation_name,
                build=self.build,
                fields=deepcopy(x=inputs.fields),
            )

        timeout = inputs.timeout
        if isinstance(timeout, Unset):
            timeout = self.timeout

        files = None
        if inputs.files is not None:
            files = {
                name: copy_part(part=part)
                for name, part in inputs.files.items()
            }  # fmt: skip

        return RequestSpec(
            method=self.method,
            is_graphql=self.graphql,
            path=render_path(self.path, inputs.path),
            params=deepcopy(x=inputs.params),
            headers=headers,
            auth=self.auth if isinstance(inputs.auth, Unset) else inputs.auth,
            timeout=copy_timeout(timeout),
            json=payload,
            data=deepcopy(x=inputs.data),
            files=files,
            content=inputs.content,
        )

    async def execute(
        self,
        inputs: Inputs,
        /,
    ) -> object:
        """
        Track the entire call and run processors outside the retry loop.
        """

        async with self.transport.active():
            request = self._request(inputs)
            path = request.path
            original = None
            if self.graphql and self.before:
                original = encode_json(request.json)

            prepared = await process(
                steps=self.before,
                value=request,
                preparing=True,
            )
            if not isinstance(prepared, RequestSpec):
                raise TypeError(_messages.INVALID_PREPROCESSOR_RESULT)
            if (
                prepared.method != self.method
                or prepared.path != path
                or prepared.is_graphql is not self.graphql
            ):
                raise ValueError(_messages.TARGET_CHANGED)
            if original is not None:
                check_headers(
                    headers=prepared.headers,
                    required=True,
                )
                prepared.headers.update(headers=GRAPHQL_HEADERS)
                if prepared.params or encode_json(prepared.json) != original:
                    raise ValueError(_messages.GRAPHQL_DATA_CHANGED)

            policy = inputs.retry
            if isinstance(policy, Unset):
                policy = self.retry

            response = await self.transport.send(
                request=prepared,
                policy=policy,
            )
            result = parse_graphql(response) if self.graphql else response

            return await process(
                steps=self.after,
                value=result,
            )
