import httpx

from app import retell_client
from app.config import settings
from tests.conftest import fn


def test_sync_retrieves_known_calls_without_replaying_dispatch(client, service, dialer, monkeypatch):
    fn(client, "verify_caller", {
        "employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"})
    fn(client, "get_shift", {"shift_date": "2027-01-14", "start_time": "07:00"})
    fn(client, "log_call_off", {"reason": "sick"})
    before = service.store.snapshot()
    monkeypatch.setattr(settings, "retell_api_key", "test-key")

    def transport(request):
        if request.url.path == "/v3/list-calls":
            import json
            body = json.loads(request.content)
            assert "inbound_1" in body["filter_criteria"]["call_id"]["value"]
            return httpx.Response(200, json={"items": [{"call_id": "inbound_1"}],
                                             "has_more": False})
        assert request.url.path == "/v2/get-call/inbound_1"
        return httpx.Response(200, json={
            "call_id": "inbound_1", "direction": "inbound", "transcript": "Synthetic conversation",
            "call_status": "ended", "call_analysis": {"call_summary": "Call-off recorded."}})

    monkeypatch.setattr(retell_client, "history_client", lambda: httpx.Client(
        base_url="https://api.retellai.com", transport=httpx.MockTransport(transport)))
    for _ in range(2):
        response = client.post("/api/calls/sync")
        assert response.status_code == 200
        assert response.json()["synced"] == 1
    after = service.store.snapshot()
    assert after["calls"]["inbound_1"]["transcript"] == "Synthetic conversation"
    assert after["calls"]["inbound_1"]["summary"] == "Call-off recorded."
    assert after["calloffs"] == before["calloffs"]
    assert after["offers"] == before["offers"]
    assert after["seen_events"] == before["seen_events"]
    assert len(dialer.calls) == 1


def test_sync_errors_are_explicit_and_do_not_write_partial_state(client, service, monkeypatch):
    monkeypatch.setattr(settings, "retell_api_key", "")
    assert client.post("/api/calls/sync").status_code == 503
    monkeypatch.setattr(settings, "retell_api_key", "test-key")
    with service.store.transaction() as state:
        state["calls"]["known"] = {"call_id": "known", "transcript": "Existing"}
    before = service.store.snapshot()
    monkeypatch.setattr(retell_client, "history_client", lambda: httpx.Client(
        base_url="https://api.retellai.com",
        transport=httpx.MockTransport(lambda request: httpx.Response(401))))
    response = client.post("/api/calls/sync")
    assert response.status_code == 502
    assert "401" in response.json()["detail"]
    assert service.store.snapshot() == before


def test_sync_rejects_unrelated_provider_records(client, service, monkeypatch):
    monkeypatch.setattr(settings, "retell_api_key", "test-key")
    with service.store.transaction() as state:
        state["calls"]["known"] = {"call_id": "known"}
    monkeypatch.setattr(retell_client, "history_client", lambda: httpx.Client(
        base_url="https://api.retellai.com", transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={
                "items": [{"call_id": "unrelated"}], "has_more": False}))))
    assert client.post("/api/calls/sync").status_code == 502
    assert "unrelated" not in service.store.snapshot()["calls"]


def test_sync_is_not_available_through_a_public_proxy(client):
    response = client.post("/api/calls/sync", headers={"x-forwarded-for": "203.0.113.1"})
    assert response.status_code == 403
