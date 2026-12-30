"""
Настройки повторов проверяются при регистрации до открытия HTTP-сессии.
"""

import math

from collections.abc import Callable

import pytest

from tenacity import AsyncRetrying, stop_after_attempt, stop_never

from api_call import ApiClient, RetryPolicy


@pytest.mark.parametrize(
    argnames="attempts",
    argvalues=[True, 1.5, 0, -1],
)
def test_positive_integer_attempt_limit(attempts: int) -> None:
    """
    Учитывает первую отправку и запрещает дробный или логический лимит.
    """

    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(max_attempts=attempts)


@pytest.mark.parametrize(
    argnames="value",
    argvalues=[math.inf, math.nan, -1.0, True, 10**400],
)
def test_finite_duration(value: float) -> None:
    """
    До отправки отклоняет некорректные лимиты времени.
    """

    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(max_elapsed=value)
    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(max_backoff=value)
    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(backoff_factor=value)
    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(jitter=value)


def test_cannot_retry_cancellation() -> None:
    """
    Политика не позволяет повторно отправить отменённый запрос.
    """

    constructor: Callable[..., RetryPolicy] = RetryPolicy
    with pytest.raises(expected_exception=TypeError):
        constructor(retry_exceptions=(BaseException,))


@pytest.mark.parametrize(
    argnames="method",
    argvalues=["POST", "PATCH", "PROPFIND"],
)
def test_method_outside_allowed_set(method: str) -> None:
    """
    Разработчик не может случайно включить повтор записи.
    """

    with pytest.raises(expected_exception=ValueError):
        RetryPolicy(retry_methods=frozenset({method}))


class CustomRetry(AsyncRetrying):
    """
    Имитирует неподдерживаемый тип шаблона.
    """


@pytest.mark.parametrize(
    argnames="policy",
    argvalues=[
        AsyncRetrying(),
        AsyncRetrying(stop=stop_never),
        CustomRetry(stop=stop_after_attempt(max_attempt_number=2)),
    ],
)
def test_requires_bounded_template(policy: AsyncRetrying) -> None:
    """
    Отказ до HTTP для шаблона без остановки или нестандартного класса.
    """

    with pytest.raises(expected_exception=ValueError):
        ApiClient(
            base_url="https://orders.test",
            retry=policy,
        )


@pytest.mark.parametrize(
    argnames="option",
    argvalues=[
        "before",
        "after",
        "before_sleep",
        "sleep",
        "retry_error_callback",
        "retry_error_cls",
    ],
)
def test_unsupported_hook(option: str) -> None:
    """
    Шаблон не подменяет отправку, сон или итог вызова.
    """

    template = AsyncRetrying(stop=stop_after_attempt(max_attempt_number=2))
    setattr(template, option, RuntimeError)
    client = ApiClient(base_url="https://orders.test")
    with pytest.raises(expected_exception=ValueError):
        client.get(retry=template)
    with pytest.raises(expected_exception=ValueError):
        _ = client.get()().retry(template)
