"""The loader must reject bad data up front, with a message that says what is wrong."""
import json
import shutil

import pytest

from app.config import ROOT
from app.store import DataError, Store
from tests.conftest import ANCHOR, TZ


def load_with(tmp_path, staff=None, shifts=None):
    data = tmp_path / "d"
    shutil.copytree(ROOT / "data", data, ignore=shutil.ignore_patterns("state"))
    for name, edit in (("staff.json", staff), ("shifts.json", shifts)):
        if edit:
            records = json.loads((data / name).read_text())
            edit(records)
            (data / name).write_text(json.dumps(records))
    return Store(data, tmp_path / "state", TZ, ANCHOR)


@pytest.mark.parametrize("edit,message", [
    (lambda r: r[0].update(acuity_level=9), "acuity_level"),
    (lambda r: r[1].update(id="S001"), "duplicate id"),
    (lambda r: r[1].update(employee_id="1001"), "duplicate employee_id"),
    (lambda r: r[0].update(max_weekly_hours=10), "below desired_weekly_hours"),
    (lambda r: r[0].pop("role"), "role"),
])
def test_broken_roster_is_rejected_with_the_reason(tmp_path, edit, message):
    with pytest.raises(DataError, match=message):
        load_with(tmp_path, staff=edit)


@pytest.mark.parametrize("edit,message", [
    (lambda r: r[0].pop("day"), "missing day"),
    (lambda r: r[1].update(id=r[0]["id"]), "duplicate shift id"),
    (lambda r: r[0].update(start="7am"), "not a HH:MM time"),
    (lambda r: r[0].update(assigned_staff_id="S999"), "unknown staff id"),
    (lambda r: r[0].update(role="LPN"), "needs LPN"),
])
def test_broken_schedule_is_rejected_with_the_reason(tmp_path, edit, message):
    with pytest.raises(DataError, match=message):
        load_with(tmp_path, shifts=edit)


def test_good_data_loads(tmp_path):
    assert load_with(tmp_path).staff


def test_local_phone_override_replaces_only_the_named_phones(tmp_path):
    import json
    import shutil

    from app.store import DataError, Store
    from tests.conftest import ANCHOR, ROOT, TZ
    data = tmp_path / "data"
    shutil.copytree(ROOT / "data", data, ignore=shutil.ignore_patterns("state", "staff.local.json"))
    base = Store(data, tmp_path / "s1", TZ, ANCHOR).staff_by_id("S002").phone
    (data / "staff.local.json").write_text(json.dumps({"S001": "+15559990001"}))
    st = Store(data, tmp_path / "s2", TZ, ANCHOR)
    assert st.staff_by_id("S001").phone == "+15559990001"
    assert st.staff_by_id("S002").phone == base
    (data / "staff.local.json").write_text(json.dumps({"S999": "+15559990001"}))
    import pytest
    with pytest.raises(DataError):
        Store(data, tmp_path / "s3", TZ, ANCHOR)


def test_function_calls_and_webhooks_are_appended_to_the_event_log(client, service):
    from tests.conftest import fn
    fn(client, "verify_caller", {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"})
    client.post("/webhooks/retell", json={"event": "call_ended", "call": {
        "call_id": "inbound_1", "transcript": "hi", "start_timestamp": 1, "end_timestamp": 2}})
    import json
    lines = [json.loads(x) for x in service.store.events_file.read_text().splitlines()]
    assert [e["kind"] for e in lines] == ["function", "call_ended"]
    assert lines[0]["duration_ms"] >= 0 and lines[1]["transcript"] == "hi"
