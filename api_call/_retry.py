"""
Retry handling for fully buffered HTTPX responses.
"""

from asyncio import sleep
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC
from email.utils import parsedate_to_datetime
from inspect import isawaitable
from math import ldexp
from random import uniform
from sys import float_info
from time import monotonic, time
from typing import TypeAlias

import httpx

from tenacity import (
    AsyncRetrying,
    Future,
    RetryCallState,
    TryAgain,
    retry_never,
    stop_after_attempt,
    stop_after_delay,
    stop_before_delay,
    stop_never,
)


_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_ALLOWED_METHODS = _SAFE_METHODS | {"PUT", "DELETE"}
_TEMPORARY_STATUS = frozenset({408, 429, 500, 502, 503, 504})
_TEMPORARY_ERROR = (
    httpx.ConnectError,
    httpx.ConnectTimeout,
    httpx.ReadTimeout,
    httpx.ReadError,
)
_DEFAULTS = AsyncRetrying()


def _seconds(
    value: object,
    /,
) -> float:
    """
    Require a finite, non-negative interval.
    """

    if (
        isinstance(value, bool)
        or not isinstance(value, int | float)
        or not 0 <= value <= float_info.max
    ):
        raise ValueError("Expected a finite non-negative interval")

    return float(value)


@dataclass(
    frozen=True,
    slots=True,
)
class RetryPolicy:
    """
    Limit the number of attempts and the time available to start retries.

    The first send counts toward `max_attempts`. GET, HEAD and OPTIONS are
    eligible by default. Include PUT or DELETE explicitly in `retry_methods`
    only when safe for the service. File uploads and streams are always sent
    at most once.
    """

    max_attempts: int = 1
    backoff_factor: float = 0.0
    max_backoff: float = 30.0
    jitter: float = 0.0
    max_elapsed: float | None = None
    retry_methods: frozenset[str] = _SAFE_METHODS

    def __post_init__(self) -> None:
        """
        Validate the limits and freeze an independent set of methods.
        """

        if type(self.max_attempts) is not int or self.max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")

        for interval in (self.backoff_factor, self.max_backoff, self.jitter):
            _seconds(interval)
        if self.max_elapsed is not None:
            _seconds(self.max_elapsed)

        methods = frozenset(self.retry_methods)
        if not methods <= _ALLOWED_METHODS:
            raise ValueError("Unsupported retry method")

        object.__setattr__(self, "retry_methods", methods)

    def _delay(
        self,
        attempt: int,
    ) -> float:
        """
        Double the delay per retry and cap the total after adding jitter.
        """

        try:
            delay = ldexp(self.backoff_factor, attempt - 1)
        except OverflowError:
            return self.max_backoff

        if self.jitter:
            delay += uniform(
                a=0,
                b=self.jitter,
            )

        return min(delay, self.max_backoff)


Retry: TypeAlias = RetryPolicy | AsyncRetrying | None
_NATIVE_LIMITS = RetryPolicy(
    max_attempts=10,
    max_elapsed=60,
    max_backoff=60,
)


def freeze_retry(
    policy: Retry,
    /,
) -> Retry:
    """
    Validate and copy the retry template when registering an operation.
    """

    if policy is None or isinstance(policy, RetryPolicy):
        return policy
    if type(policy) is not AsyncRetrying:
        raise ValueError("Expected RetryPolicy, AsyncRetrying or None")
    if (
        policy.sleep is not _DEFAULTS.sleep
        or policy.before is not _DEFAULTS.before
        or policy.after is not _DEFAULTS.after
        or policy.before_sleep is not None
        or policy.retry_error_callback is not None
        or policy.retry_error_cls is not _DEFAULTS.retry_error_cls
    ):
        raise ValueError("Unsupported AsyncRetrying callback")
    if not policy.enabled:
        return None

    stop = policy.stop
    if isinstance(stop, type(stop_never)) or not callable(stop):
        raise ValueError("AsyncRetrying requires an explicit stop strategy")
    if not callable(policy.retry) or not callable(policy.wait):
        raise ValueError("Invalid AsyncRetrying strategy")
    if (
        policy.retry is retry_never
        or (type(stop) is stop_after_attempt and stop.max_attempt_number <= 1)
        or (
            isinstance(stop, stop_after_delay | stop_before_delay)
            and stop.max_delay <= 0
        )
    ):
        return None

    return policy.copy()


def _retry_after(response: httpx.Response) -> float:
    """
    Read seconds or an HTTP date. Excessive delays prevent retries.
    """

    value = response.headers.get(
        key="Retry-After",
        default="",
    ).strip()
    if not value:
        return 0.0
    if value.isascii() and value.isdigit():
        return float(value)

    try:
        retry_at = parsedate_to_datetime(data=value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=UTC)

        return max(0.0, retry_at.timestamp() - time())
    except (ValueError, TypeError, OverflowError, OSError):
        return 0.0


async def _evaluate(
    strategy: Callable[[RetryCallState], object],
    state: RetryCallState,
) -> object:
    """
    Accept a strategy that returns an awaitable.
    """

    result = strategy(state)
    if isawaitable(result):
        result = await result

    return result


def _decision(
    value: object,
    /,
) -> bool:
    """
    Require explicit boolean decisions from retry and stop strategies.
    """

    if not isinstance(value, bool):
        raise ValueError("Expected a boolean from retry or stop")

    return value


def _result(state: RetryCallState) -> httpx.Response:
    """
    Return the final response or propagate the original exception.
    """

    assert state.outcome is not None
    response: httpx.Response = state.outcome.result()
    return response


class _BudgetExpired(Exception):
    """
    Stop Tenacity when the next attempt would exceed the time budget.
    """


class _Attempts:
    """
    Coordinate Tenacity strategies within a single call's budget.
    """

    def __init__(
        self,
        limits: RetryPolicy,
        template: AsyncRetrying | None,
    ) -> None:
        """
        Start the clock immediately before the first attempt.
        """

        self.limits = limits
        self.template = template
        self.started = monotonic()
        self.previous: Future | None = None

    def expired(
        self,
        delay: float = 0,
    ) -> bool:
        """
        Check whether the next delay fits in the remaining budget.
        """

        limit = self.limits.max_elapsed
        return limit is not None and monotonic() - self.started + delay >= limit

    def before(
        self,
        state: RetryCallState,
    ) -> None:
        """
        Account for scheduling delays after waking up.
        """

        if state.attempt_number > 1 and self.expired():
            raise _BudgetExpired

    async def retry(
        self,
        state: RetryCallState,
    ) -> bool:
        """
        Apply the custom retry strategy only to transient failures.
        """

        assert state.outcome is not None
        if state.outcome.failed:
            if not isinstance(state.outcome.exception(), _TEMPORARY_ERROR):
                return False
        elif _result(state=state).status_code not in _TEMPORARY_STATUS:
            return False

        if self.template is None:
            return True

        return _decision(
            await _evaluate(
                strategy=self.template.retry,
                state=state,
            )
        )

    async def wait(
        self,
        state: RetryCallState,
    ) -> float:
        """
        Consider Retry-After before stopping and guard against TryAgain.
        """

        assert state.outcome is not None
        if isinstance(state.outcome.exception(), TryAgain):
            return 0.0

        if self.template is None:
            delay = self.limits._delay(attempt=state.attempt_number)
        else:
            delay = _seconds(
                await _evaluate(
                    strategy=self.template.wait,
                    state=state,
                )
            )

        if state.outcome.failed:
            return delay

        return max(delay, _retry_after(response=_result(state=state)))

    async def stop(
        self,
        state: RetryCallState,
    ) -> bool:
        """
        Reject forced retries when Tenacity bypasses the retry predicate.
        """

        assert state.outcome is not None
        if isinstance(state.outcome.exception(), TryAgain):
            return True
        if self.template is not None:
            decision = await _evaluate(
                strategy=self.template.stop,
                state=state,
            )
            if _decision(decision):
                return True

        self.previous = state.outcome
        return (
            state.attempt_number >= self.limits.max_attempts
            or state.upcoming_sleep > self.limits.max_backoff
            or self.expired(delay=state.upcoming_sleep)
        )


async def send_with_retry(
    send: Callable[[], Awaitable[httpx.Response]],
    *,
    method: str,
    replayable: bool,
    policy: Retry,
) -> httpx.Response:
    """
    Send single-use requests directly and isolate retry loops per call.
    """

    limits = policy if isinstance(policy, RetryPolicy) else _NATIVE_LIMITS
    if (
        policy is None
        or not replayable
        or method not in limits.retry_methods
        or limits.max_attempts == 1
        or limits.max_elapsed == 0
    ):
        return await send()

    template = policy if isinstance(policy, AsyncRetrying) else None
    attempts = _Attempts(
        limits=limits,
        template=template,
    )
    retrying = (template or _DEFAULTS).copy(
        before=attempts.before,
        retry=attempts.retry,
        wait=attempts.wait,
        stop=attempts.stop,
        sleep=sleep,
        retry_error_callback=_result,
    )
    try:
        return await retrying(fn=send)
    except _BudgetExpired:
        # Keep the transport exception separate from Tenacity control flow.
        assert attempts.previous is not None

    response: httpx.Response = attempts.previous.result()
    return response
