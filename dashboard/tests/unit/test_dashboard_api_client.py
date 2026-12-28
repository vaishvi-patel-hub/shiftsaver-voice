from datetime import datetime, timezone

import httpx
import pytest

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardAPIError,
)


def test_dashboard_client_sends_service_key_only_to_api_and_parses_cases():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "case_id": "case-001",
                        "source": "phase1_simulation",
                        "staff_id": "staff-001",
                        "shift_id": "shift-001",
                        "state": "searching",
                        "opened_at": "2026-12-27T00:00:00Z",
                        "updated_at": "2026-12-27T00:10:00Z",
                        "has_confirmed_call_off": True,
                        "escalation_required": False,
                    }
                ],
                "total": 1,
            },
        )

    client = DashboardAPIClient(
        "https://api.example.test",
        "test-service-key",
        transport=httpx.MockTransport(handle),
    )
    try:
        response = client.list_coverage_cases()
    finally:
        client.close()

    assert len(requests) == 1
    assert requests[0].method == "GET"
    assert requests[0].url.path == "/coverage-cases"
    assert requests[0].headers["X-API-Key"] == "test-service-key"
    assert response.total == 1
    assert response.items[0].case_id == "case-001"


def test_dashboard_client_sends_state_and_opened_at_filter():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"items": [], "total": 0})

    client = DashboardAPIClient(
        "https://api.example.test",
        "test-service-key",
        transport=httpx.MockTransport(handle),
    )
    opened_from = datetime(2026, 12, 1, tzinfo=timezone.utc)
    opened_to = datetime(2026, 12, 31, tzinfo=timezone.utc)
    try:
        client.list_coverage_cases(
            states=["searching", "escalated"],
            opened_from=opened_from,
            opened_to=opened_to,
        )
    finally:
        client.close()

    query = requests[0].url.params
    assert query.get_list("state") == ["searching", "escalated"]
    assert query["opened_from"].startswith("2026-12-01T00:00:00")
    assert query["opened_to"].startswith("2026-12-31T00:00:00")


@pytest.mark.parametrize("status_code", [401, 403, 500, 503])
def test_dashboard_client_hides_backend_error_details(status_code):
    secret = "service-secret"

    def handle(_request):
        return httpx.Response(
            status_code,
            json={"error": {"code": "failure", "message": secret}},
        )

    client = DashboardAPIClient(
        "https://api.example.test",
        secret,
        transport=httpx.MockTransport(handle),
    )
    try:
        with pytest.raises(DashboardAPIError) as error:
            client.list_coverage_cases()
    finally:
        client.close()

    assert secret not in str(error.value)


def test_dashboard_client_rejects_malformed_backend_response():
    def handle(_request):
        return httpx.Response(200, json={"items": [{"case_id": "incomplete"}]})

    client = DashboardAPIClient(
        "https://api.example.test",
        "test-service-key",
        transport=httpx.MockTransport(handle),
    )
    try:
        with pytest.raises(DashboardAPIError, match="invalid"):
            client.list_coverage_cases()
    finally:
        client.close()


def test_dashboard_client_reports_transport_errors_safely(caplog):
    def handle(_request):
        raise httpx.TimeoutException("timeout with secret")

    client = DashboardAPIClient(
        "https://api.example.test",
        "test-service-key",
        transport=httpx.MockTransport(handle),
    )
    try:
        with pytest.raises(DashboardAPIError) as error:
            client.list_coverage_cases()
    finally:
        client.close()

    assert "secret" not in str(error.value)
    assert "secret" not in caplog.text
