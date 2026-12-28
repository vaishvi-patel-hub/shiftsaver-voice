import pytest

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardConfigurationError,
)
from shiftsaver_voice_api.dashboard.config import carecenter_timezone_from_env


def test_dashboard_configuration_requires_api_url_and_service_key(monkeypatch):
    monkeypatch.delenv("CARETAKER_API_BASE_URL", raising=False)
    monkeypatch.delenv("CARETAKER_SERVICE_API_KEY", raising=False)

    with pytest.raises(DashboardConfigurationError, match="required"):
        DashboardAPIClient.from_env()


def test_dashboard_configuration_rejects_public_plain_http():
    with pytest.raises(DashboardConfigurationError, match="HTTPS"):
        DashboardAPIClient(
            "http://api.example.com",
            "test-service-key",
        )


def test_dashboard_configuration_allows_loopback_http():
    client = DashboardAPIClient(
        "http://127.0.0.1:8000",
        "test-service-key",
    )
    client.close()


def test_dashboard_configuration_never_echoes_service_key():
    secret = "very-secret-service-key"

    with pytest.raises(DashboardConfigurationError) as error:
        DashboardAPIClient("not a url", secret)

    assert secret not in str(error.value)


def test_dashboard_timezone_is_required_and_must_be_valid():
    with pytest.raises(DashboardConfigurationError, match="required"):
        carecenter_timezone_from_env({})
    with pytest.raises(DashboardConfigurationError, match="valid IANA timezone"):
        carecenter_timezone_from_env(
            {"CARETAKER_CARECENTER_TIMEZONE": "not-a-timezone"}
        )


def test_dashboard_timezone_uses_configured_carecenter_zone():
    assert (
        carecenter_timezone_from_env(
            {"CARETAKER_CARECENTER_TIMEZONE": "America/New_York"}
        )
        == "America/New_York"
    )
