"""Правила формирования имён и адресов."""

import httpx
import pytest

from api_call import ApiClient, utils


@pytest.mark.parametrize(
    argnames=("url", "expected"),
    argvalues=[
        ("https://ORDERS.test:443/v1", "orders.test"),
        ("http://orders.test:80/", "orders.test"),
        ("http://orders.test:443", "orders.test:443"),
        ("https://[::1]:8443/api", "[::1]:8443"),
    ],
)
def test_automatic_name(
    url: str,
    expected: str,
) -> None:
    """
    Исключает путь и стандартный порт из имени клиента.
    """

    assert ApiClient(base_url=url).client_name == expected
    assert (
        ApiClient(
            base_url=url,
            client_name="orders",
        ).client_name
        == "orders"
    )


@pytest.mark.parametrize(
    argnames="address",
    argvalues=[
        "",
        "/api",
        "//example.test",
        "ftp://example.test",
        "http://example.test:0",
        "https://user:pass@example.test",
        "https://example.test/?x=1",
        "https://example.test/#secret",
        "https://example.test/../a",
        "https://example.test/%252e%252e/a",
        "https://example.test:70000/",
    ],
)
def test_bad_base(address: str) -> None:
    """
    Отклоняет неподходящий адрес без вывода секретов.
    """

    with pytest.raises(expected_exception=ValueError) as error:
        ApiClient(base_url=address)
    assert "pass" not in str(object=error.value)
    assert "secret" not in str(object=error.value)


@pytest.mark.parametrize(
    argnames=("base", "path", "expected"),
    argvalues=[
        ("/api", "", "/api"),
        ("/api", "/", "/api/"),
        ("/api/", "", "/api/"),
        ("/api/", "/", "/api/"),
        ("/api", "/orders", "/api/orders"),
        ("/api/", "orders", "/api/orders"),
        ("/a%20b", "/orders", "/a%20b/orders"),
        ("", "/", "/"),
    ],
)
def test_prefix(
    base: str,
    path: str,
    expected: str,
) -> None:
    """
    Сохраняет префикс и различает путь без суффикса и со слешем.
    """

    url = httpx.URL(url=f"https://example.test{base}")
    assert utils.target_url(url, path).raw_path == expected.encode()
