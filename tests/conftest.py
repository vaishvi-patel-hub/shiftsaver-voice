"""Shared test fixtures: a fixed date, a fixed clock, a temporary state folder and a fake phone."""
import json
import shutil
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import ROOT, load_yaml
from app.main import app, get_service
from app.service import ShiftService
from app.store import Store

TZ = ZoneInfo("America/New_York")
ANCHOR = date(2027, 1, 13)                       # "today" in the sample data
NOW = datetime(2027, 1, 14, 5, 0, tzinfo=TZ)     # 5 a.m. tomorrow: two hours before the 7 a.m. shift
CALLOFF_SHIFT = "SH040"                          # Maria Lopez, tomorrow 07:00-15:00, Memory Care


class FakeDialer:
    """Stands in for Retell: records who we 'called' and returns fake call IDs."""
    def __init__(self):
        self.calls = []

    def __call__(self, to_number, agent_id, variables, metadata):
        self.calls.append({"to": to_number, "agent": agent_id, "vars": variables, "meta": metadata})
        return f"call_{len(self.calls)}"


@pytest.fixture
def cfg():
    return load_yaml("ranking.yaml")


@pytest.fixture
def policy():
    return load_yaml("policy.yaml")


@pytest.fixture
def store(tmp_path):
    """Use a copy of the data with the fictional 555 phone numbers, so tests do not depend on
    whatever real test phones were put in data/staff.json for live calls."""
    data = tmp_path / "data"
    shutil.copytree(ROOT / "data", data, ignore=shutil.ignore_patterns("state", "staff.local.json"))
    staff = json.loads((data / "staff.json").read_text())
    for i, s in enumerate(staff, start=1):
        s["phone"] = f"+1555010{i:04d}"[:12]
    staff[11]["phone"] = staff[10]["phone"]
    (data / "staff.json").write_text(json.dumps(staff))
    return Store(data, tmp_path / "state", TZ, ANCHOR)


@pytest.fixture
def committed_store(tmp_path):
    """Load the committed roster and schedule unchanged, without local phone overrides."""
    data = tmp_path / "committed-data"
    data.mkdir()
    for name in ("staff.json", "shifts.json"):
        shutil.copyfile(ROOT / "data" / name, data / name)
    return Store(data, tmp_path / "committed-state", TZ, ANCHOR)


@pytest.fixture
def dialer():
    return FakeDialer()


@pytest.fixture
def service(store, cfg, policy, dialer):
    return ShiftService(store, cfg, policy, dialer, outbound_agent_id="agent_out",
                        supervisor_phone="+15550109999",
                        clock=lambda: NOW)


@pytest.fixture
def client(service):
    app.dependency_overrides[get_service] = lambda: service
    yield TestClient(app, client=("127.0.0.1", 50000))
    app.dependency_overrides.clear()


def fn(client, name, args, call_id="inbound_1", from_number="+15550100001"):
    """Send a request shaped exactly like Retell's custom-function call."""
    body = {"name": name, "call": {"call_id": call_id, "from_number": from_number}, "args": args}
    return client.post(f"/functions/{name}", json=body)
