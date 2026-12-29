import apicall


def test_package_exposes_api_client() -> None:
    assert hasattr(apicall, "ApiClient")


def test_package_does_not_expose_sync_base_abstractions() -> None:
    assert not hasattr(apicall, "BaseApiCall")
    assert not hasattr(apicall, "BaseHttpClient")
