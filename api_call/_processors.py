"""Validate single-argument processors and run them in sequence."""

import inspect

from collections.abc import Awaitable, Callable, Iterable
from typing import TypeAlias, TypeVar

from . import _messages
from ._types import RequestSpec


T = TypeVar("T", covariant=True)
A = TypeVar("A")
B = TypeVar("B")
U = TypeVar("U")

Step: TypeAlias = Callable[[A], B | Awaitable[B]]
AsyncStep: TypeAlias = Callable[[A], Awaitable[B]]
Prepare: TypeAlias = Step[RequestSpec, RequestSpec]
Processor: TypeAlias = Callable[..., object]
Pipeline: TypeAlias = tuple[Processor, ...]


def checked(steps: Iterable[Processor]) -> Pipeline:
    """
    Reject continuation-based middleware and ambiguous signatures.
    """

    result = tuple(steps)
    for step in result:
        try:
            signature = inspect.signature(obj=step)
            signature.bind(object())
        except (ValueError, TypeError):
            raise TypeError(_messages.INVALID_PROCESSOR) from None

        for parameter in signature.parameters.values():
            if parameter.kind == inspect.Parameter.VAR_POSITIONAL:
                raise TypeError(_messages.AMBIGUOUS_PROCESSOR)

    return result


async def process(
    steps: Pipeline,
    value: object,
    *,
    preparing: bool = False,
) -> object:
    """
    Await each step as needed and validate request processor output.
    """

    for step in steps:
        value = step(value)
        if inspect.isawaitable(object=value):
            value = await value
        if preparing and not isinstance(value, RequestSpec):
            raise TypeError(_messages.INVALID_PREPROCESSOR_RESULT)

    return value
