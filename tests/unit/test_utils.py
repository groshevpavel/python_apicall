from apicall import utils


def test_strip_none_keeps_falsey_values() -> None:
    assert utils.strip_none(enabled=False, count=0, name="", missing=None) == {
        "enabled": False,
        "count": 0,
        "name": "",
    }


def test_merge_headers_replaces_names_case_insensitively() -> None:
    assert utils.merge_headers(
        {"Authorization": "base", "Accept": "application/json"},
        {"authorization": "override"},
    ) == {
        "authorization": "override",
        "Accept": "application/json",
    }


def test_compose_url_accepts_absolute_request_paths() -> None:
    assert utils.compose_url(
        "https://example.test/api",
        "https://other.test/reports",
    ) == "https://other.test/reports"
