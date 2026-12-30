"""Reusable REST and GraphQL operations."""

from typing import Generic, ParamSpec, overload

from . import _messages
from ._pending import BuildChannels, DocumentChannels, PendingCall, RestChannels
from ._processors import A, AsyncStep, B, Processor, Step, T, U


P = ParamSpec("P")


class ApiCall(RestChannels[T]):
    """
    A reusable REST operation bound to a method and path template.

    Keyword arguments matching placeholders fill the path. Other fields
    become query parameters for GET, HEAD, OPTIONS and DELETE or a JSON body
    for POST, PUT and PATCH.
    """

    __slots__ = ()

    def __call__(
        self,
        /,
        **fields: object,
    ) -> PendingCall[T]:
        """
        Capture request fields, including any field named `self`.
        """

        return self._branch(self._operation.shortcut(fields))

    @overload
    def postprocessors(
        self,
        first: AsyncStep[T, U],
        /,
    ) -> "ApiCall[U]":
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, U],
        /,
    ) -> "ApiCall[U]":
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
    ) -> "ApiCall[U]":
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
    ) -> "ApiCall[U]":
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
    ) -> "ApiCall[U]":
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
    ) -> "ApiCall[U]":
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def postprocessors(
        self,
        *steps: Processor,
    ) -> "ApiCall[object]":
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def postprocessors(
        self,
        *steps: Processor,
    ) -> "ApiCall[object]":
        """
        Append response processors in left-to-right order.
        """

        return self._append(steps)

    after = postprocessors


class GraphQLCall(DocumentChannels[T]):
    """
    A reusable GraphQL operation defined by a document and variables.
    """

    __slots__ = ()

    def __call__(
        self,
        /,
        **fields: object,
    ) -> PendingCall[T]:
        """
        Use the keyword arguments directly as GraphQL variables.
        """

        return self._branch(self._operation.shortcut(fields))

    @overload
    def postprocessors(
        self,
        first: AsyncStep[T, U],
        /,
    ) -> "GraphQLCall[U]":
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, U],
        /,
    ) -> "GraphQLCall[U]":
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
    ) -> "GraphQLCall[U]":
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
    ) -> "GraphQLCall[U]":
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
    ) -> "GraphQLCall[U]":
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
    ) -> "GraphQLCall[U]":
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def postprocessors(
        self,
        *steps: Processor,
    ) -> "GraphQLCall[object]":
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def postprocessors(
        self,
        *steps: Processor,
    ) -> "GraphQLCall[object]":
        """
        Append response processors in left-to-right order.
        """

        return self._append(steps)

    after = postprocessors


class GraphQLBuildCall(BuildChannels[T], Generic[T, P]):
    """
    Preserve the builder signature and defer construction until execution.
    """

    __slots__ = ()

    def __call__(
        self,
        /,
        *args: P.args,
        **fields: P.kwargs,
    ) -> PendingCall[T]:
        """
        Accept the builder's keyword arguments.
        """

        if args:
            raise TypeError(_messages.POSITIONAL_BUILDER_ARGUMENTS)

        return self._branch(self._operation.shortcut(fields))

    @overload
    def postprocessors(
        self,
        first: AsyncStep[T, U],
        /,
    ) -> "GraphQLBuildCall[U, P]":
        """
        Infer the awaited result of one asynchronous step.
        """

        ...

    @overload
    def postprocessors(
        self,
        first: Step[T, U],
        /,
    ) -> "GraphQLBuildCall[U, P]":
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
    ) -> "GraphQLBuildCall[U, P]":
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
    ) -> "GraphQLBuildCall[U, P]":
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
    ) -> "GraphQLBuildCall[U, P]":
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
    ) -> "GraphQLBuildCall[U, P]":
        """
        Infer the result of three steps.
        """

        ...

    @overload
    def postprocessors(
        self,
        *steps: Processor,
    ) -> "GraphQLBuildCall[object, P]":
        """
        Leave the output of a dynamic pipeline for the caller to narrow.
        """

        ...

    def postprocessors(
        self,
        *steps: Processor,
    ) -> "GraphQLBuildCall[object, P]":
        """
        Append response processors in left-to-right order.
        """

        return self._append(steps)

    after = postprocessors
