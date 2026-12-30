"""Build one call and execute it via await or run()."""

from collections.abc import AsyncIterable, Awaitable, Generator, Mapping
from copy import deepcopy
from dataclasses import dataclass, field, replace
from typing import Generic, Self, TypeAlias, cast, overload

from . import _messages
from ._operation import Inputs, Operation, Reservation, copy_part
from ._processors import (
    A,
    AsyncStep,
    B,
    Prepare,
    Processor,
    Step,
    T,
    U,
    checked,
)
from ._retry import Retry, freeze_retry
from ._types import UNSET, Auth, Content, HeaderInput, Timeout, Unset
from .utils import copy_timeout, sanitize_headers


_Values: TypeAlias = Mapping[str, object]


def _fields(
    values: _Values | Unset,
    fields: dict[str, object],
    /,
) -> dict[str, object]:
    """
    Require a mapping or keyword arguments, never both.
    """

    if isinstance(values, Unset):
        return fields
    if fields:
        raise ValueError(_messages.CONFLICTING_CHANNELS)
    if not isinstance(values, Mapping):
        raise TypeError(_messages.EXPECTED_MAPPING)

    return dict(values)


def _extend(
    base: _Values | None,
    values: _Values | Unset,
    fields: dict[str, object],
    /,
) -> dict[str, object]:
    """
    Add previously unused field names to the current input.
    """

    extra = _fields(values, fields)
    if base and base.keys() & extra.keys():
        raise ValueError(_messages.DUPLICATE_PARAMETER)

    return {**(base or {}), **deepcopy(x=extra)}


@dataclass(
    frozen=True,
    eq=False,
    slots=True,
    repr=False,
    kw_only=True,
)
class Channels(Generic[T]):
    """
    Options shared by an operation and its pending calls.
    """

    _operation: Operation
    _inputs: Inputs = field(default_factory=Inputs)
    _started: Reservation = field(
        default_factory=Reservation,
        init=False,
    )

    def _available(self) -> None:
        """
        Reject changes to a branch that has already started.
        """

        if self._started.used:
            raise RuntimeError(_messages.CALL_ALREADY_STARTED)

    def _branch(
        self,
        inputs: Inputs,
        /,
    ) -> "PendingCall[T]":
        """
        Create a branch with independent execution state.
        """

        self._available()
        return PendingCall(
            _operation=self._operation,
            _inputs=inputs,
        )

    def headers(
        self,
        values: HeaderInput | Unset = UNSET,
        /,
        **fields: str,
    ) -> "PendingCall[T]":
        """
        Add headers to this call, comparing field names case-insensitively.
        """

        self._available()
        if not isinstance(values, Unset | Mapping):
            raise TypeError(_messages.EXPECTED_MAPPING)
        if not isinstance(values, Unset) and fields:
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        extra = sanitize_headers(
            fields if isinstance(values, Unset) else values
        )
        headers = self._inputs.headers.copy()
        for name, value in extra.items():
            if name in headers:
                raise ValueError(_messages.DUPLICATE_PARAMETER)
            headers[name] = value

        return self._branch(replace(self._inputs, headers=headers))

    def auth(
        self,
        value: Auth,
        /,
    ) -> "PendingCall[T]":
        """
        Set Basic authentication for this call or disable it with None.
        """

        self._available()
        if self._inputs.auth is not UNSET:
            raise ValueError(_messages.DUPLICATE_PARAMETER)

        return self._branch(replace(self._inputs, auth=value))

    def timeout(
        self,
        value: Timeout,
        /,
    ) -> "PendingCall[T]":
        """
        Override the HTTPX timeout, including individual phase limits.
        """

        self._available()
        if self._inputs.timeout is not UNSET:
            raise ValueError(_messages.DUPLICATE_PARAMETER)

        return self._branch(replace(self._inputs, timeout=copy_timeout(value)))

    def retry(
        self,
        policy: Retry,
        /,
    ) -> "PendingCall[T]":
        """
        Override the retry policy for one call or disable retries with None.
        """

        self._available()
        if self._inputs.retry is not UNSET:
            raise ValueError(_messages.DUPLICATE_PARAMETER)

        return self._branch(replace(self._inputs, retry=freeze_retry(policy)))

    def preprocessors(
        self,
        *steps: Prepare,
    ) -> Self:
        """
        Return a copy with additional request processors.
        """

        self._available()
        before = self._operation.before + checked(steps=steps)
        return replace(self, _operation=replace(self._operation, before=before))

    before = preprocessors

    def _append(
        self,
        steps: tuple[Processor, ...],
        /,
    ) -> Self:
        """
        Append response processors while preserving the type of branch.
        """

        self._available()
        after = self._operation.after + checked(steps=steps)
        return replace(self, _operation=replace(self._operation, after=after))


class RestChannels(Channels[T]):
    """
    Explicit inputs for REST operations.
    """

    __slots__ = ()

    def _rest(
        self,
        *,
        params: bool = False,
    ) -> Inputs:
        """
        Allow extra query parameters after a short POST, PUT or PATCH call.
        """

        self._available()
        if self._operation.graphql:
            raise ValueError(_messages.CONFLICTING_CHANNELS)
        if self._inputs.short and not (
            params and self._operation.json_shortcut
        ):
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        return self._inputs

    def path(
        self,
        values: Mapping[str, str | int] | Unset = UNSET,
        /,
        **fields: str | int,
    ) -> "PendingCall[T]":
        """
        Supply values for placeholders in the path template.
        """

        inputs = self._rest()
        path = _extend(inputs.path, values, dict(fields))
        return self._branch(replace(inputs, path=path))

    def params(
        self,
        values: _Values | Unset = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Add new query parameters and reject duplicate keys.
        """

        inputs = self._rest(params=True)
        params = _extend(inputs.params, values, fields)
        return self._branch(replace(inputs, params=params))

    def body(
        self,
        value: object = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Supply a JSON body. Empty arguments send an object and None sends
        null.
        """

        inputs = self._rest()
        if value is not UNSET and fields:
            raise ValueError(_messages.CONFLICTING_CHANNELS)
        if (
            inputs.json is not UNSET
            or inputs.content is not None
            or inputs.data is not None
            or inputs.files is not None
        ):
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        body = deepcopy(x=fields if value is UNSET else value)

        return self._branch(replace(inputs, json=body))

    def content(
        self,
        value: Content,
        /,
    ) -> "PendingCall[T]":
        """
        Supply text, bytes or a single-use asynchronous byte stream.
        """

        inputs = self._rest()
        if (
            inputs.json is not UNSET
            or inputs.content is not None
            or inputs.data is not None
            or inputs.files is not None
        ):
            raise ValueError(_messages.CONFLICTING_CHANNELS)
        if not isinstance(value, bytes | str | AsyncIterable):
            raise TypeError(_messages.INVALID_CONTENT)

        resources = (Reservation(),) if isinstance(value, AsyncIterable) else ()

        return self._branch(
            replace(
                inputs,
                content=value,
                resources=resources,
            )
        )

    def form(
        self,
        values: _Values | Unset = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Add form fields, optionally alongside multipart file uploads.
        """

        inputs = self._rest()
        if inputs.json is not UNSET or inputs.content is not None:
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        data = _extend(inputs.data, values, fields)

        return self._branch(replace(inputs, data=data))

    def files(
        self,
        values: _Values | Unset = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Store unread files and share their reservations across child
        branches.
        """

        inputs = self._rest()
        if inputs.json is not UNSET or inputs.content is not None:
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        files = dict(inputs.files or {})
        resources = inputs.resources
        for name, part in _fields(values, fields).items():
            if name in files:
                raise ValueError(_messages.DUPLICATE_PARAMETER)
            content = part
            if isinstance(part, tuple) and len(part) >= 2:
                content = part[1]

            if not isinstance(content, str | bytes):
                resources += (Reservation(),)
            files[name] = copy_part(part=part)

        return self._branch(
            replace(
                inputs,
                files=files,
                resources=resources,
            )
        )


class DocumentChannels(Channels[T]):
    """
    Variables for a GraphQL document.
    """

    __slots__ = ()

    def variables(
        self,
        values: _Values | Unset = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Preserve an explicitly empty mapping of GraphQL variables.
        """

        self._available()
        if self._operation.document is None or self._inputs.short:
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        variables = _extend(self._inputs.fields, values, fields)

        return self._branch(replace(self._inputs, fields=variables))


class BuildChannels(Channels[T]):
    """
    Keyword arguments for a GraphQL builder.
    """

    __slots__ = ()

    def arguments(
        self,
        values: _Values | Unset = UNSET,
        /,
        **fields: object,
    ) -> "PendingCall[T]":
        """
        Pass arguments to the builder when the call starts.
        """

        self._available()
        if self._operation.build is None or self._inputs.short:
            raise ValueError(_messages.CONFLICTING_CHANNELS)

        arguments = _extend(self._inputs.fields, values, fields)

        return self._branch(replace(self._inputs, fields=arguments))


class PendingCall(
    RestChannels[T],
    DocumentChannels[T],
    BuildChannels[T],
    Awaitable[T],
):
    """
    A single-use awaitable with its own request data and settings.

    Each change returns a new branch. After execution starts the branch
    cannot be changed or reused, even if the request fails or is cancelled.
    """

    __slots__ = ()

    def __await__(self) -> Generator[object, None, T]:
        """
        Use the same execution path for direct awaits and scheduled tasks.
        """

        return self.run().__await__()

    async def run(self) -> T:
        """
        Reserve this branch and any shared streams before the first
        suspension.

        Pass the coroutine returned by this method to `asyncio.create_task`.
        """

        self._available()
        self._started.used = True
        for resource in self._inputs.resources:
            if resource.used:
                raise RuntimeError(_messages.STREAM_ALREADY_USED)

        for resource in self._inputs.resources:
            resource.used = True

        return cast(T, await self._operation.execute(self._inputs))

    @overload
    def postprocessors(
        self,
        first: AsyncStep[T, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the result of one step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, A],
        second: AsyncStep[A, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the result of two steps ending in an asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, A],
        second: Step[A, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the result of two steps.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, A],
        second: Step[A, B],
        third: AsyncStep[B, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the result of three steps ending in an asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, A],
        second: Step[A, B],
        third: Step[B, U],
        /,
    ) -> "PendingCall[U]":
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def postprocessors(
        self,
        *steps: Processor,
    ) -> "PendingCall[object]":
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def postprocessors(
        self,
        *steps: Processor,
    ) -> "PendingCall[object]":
        """
        Append response processors in left-to-right order.
        """

        return self._append(steps)

    after = postprocessors
