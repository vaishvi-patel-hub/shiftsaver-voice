"""Shared, isolated fixtures for the synthetic ShiftSaver test suite.

These fixtures never alter the runtime policy file, make telephone calls, or
write to the project's runtime state. The fixed clock matches the existing
scenario tests and the day-offset roster.
"""
from datetime import date, datetime
import shutil
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import ROOT, load_yaml, settings
from app.main import app, get_service
from app.service import ShiftService
from app.store import Store

TZ = ZoneInfo("America/New_York")
ANCHOR = date(2027, 1, 13)
NOW = datetime(2027, 1, 13, 5, 0, tzinfo=TZ)
CALLOFF_SHIFT = "SH040"


class FakeDialer:
    """Capture synthetic outbound offers in order; never contact a provider."""

    def __init__(self):
        self.calls = []

    def __call__(self, to, agent, variables, metadata):
        self.calls.append({
            "to": to, "agent": agent, "vars": dict(variables), "meta": dict(metadata)
        })
        return f"call_{len(self.calls)}"


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    # Defaults for local test HTTP requests; individual tests can change them.
    monkeypatch.setattr(settings, "dry_run", True)
    monkeypatch.setattr(settings, "verify_signature", False)
    monkeypatch.setattr(settings, "sms_provider", "console")
    monkeypatch.setattr(settings, "allowed_dial_numbers", [])
    monkeypatch.setattr(settings, "dial_redirect_to", "")
    monkeypatch.setattr(settings, "state_dir", tmp_path / "unused_runtime_state")


@pytest.fixture
def cfg():
    return load_yaml("ranking.yaml")


@pytest.fixture
def policy():
    # Tests explicitly exercise the mismatch-OTP policy. The committed demo
    # configuration may have OTP off; do not change that runtime configuration.
    value = load_yaml("policy.yaml")
    value["verification"]["otp"] = "on_caller_id_mismatch"
    return value


@pytest.fixture
def store(tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    for filename in ("staff.json", "shifts.json"):
        shutil.copyfile(ROOT / "data" / filename, data_dir / filename)
    return Store(data_dir, tmp_path / "state", TZ, ANCHOR)


@pytest.fixture
def dialer():
    return FakeDialer()


@pytest.fixture
def service(store, cfg, policy, dialer):
    return ShiftService(
        store, cfg, policy, dialer,
        outbound_agent_id="agent_out",
        supervisor_agent_id="agent_sup",
        supervisor_phone="+15550109999",
        clock=lambda: NOW,
        sms=lambda _to, _body: "test-console",
    )


@pytest.fixture
def client(service):
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_service] = lambda: service
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def fn(client, name, args, *, call_id="inbound_1", from_number="+15550100001"):
    """Simulate the request envelope sent by Retell to the local API."""
    return client.post(
        f"/functions/{name}",
        json={
            "name": name,
            "call": {"call_id": call_id, "from_number": from_number},
            "args": args,
        },
    )
