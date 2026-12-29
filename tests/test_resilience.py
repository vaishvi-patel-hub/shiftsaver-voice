"""What happens when things go wrong: failed dials, missing webhooks, time running out."""
from datetime import datetime

from app.service import ShiftService
from tests.conftest import TZ, fn

MARIA = {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}


def call_off(client):
    fn(client, "verify_caller", MARIA)
    fn(client, "get_shift", {"shift_date": "2027-01-14", "start_time": "07:00"})
    return fn(client, "log_call_off", {"reason": "sick"}).json()


def test_a_failed_dial_moves_straight_to_the_next_person(store, cfg, policy, client, service):
    attempts = []

    def flaky(to, agent, variables, meta):
        attempts.append(meta.get("staff_id"))
        if len(attempts) == 1:
            raise RuntimeError("carrier error")
        return f"call_{len(attempts)}"

    service.dial = flaky
    call_off(client)
    st = service.store.snapshot()
    outcomes = [o["outcome"] for o in st["offers"].values()]
    assert outcomes == ["dial_failed", "pending"]
    assert len(set(attempts)) == 2


def test_missing_webhook_can_be_skipped_from_the_dashboard(client, dialer):
    r = call_off(client)
    client.post(f"/api/calloffs/{r['calloff_id']}/advance")
    assert len(dialer.calls) == 2


def test_no_second_call_while_someone_is_still_on_the_line(client, service, dialer):
    r = call_off(client)
    service.dispatch_next(r["calloff_id"])  # e.g. a duplicate trigger
    assert len(dialer.calls) == 1


def test_shift_starting_too_soon_escalates_instead_of_dialling(store, cfg, policy, dialer):
    late = ShiftService(store, cfg, policy, dialer, outbound_agent_id="a",
                        supervisor_phone="+15550109999", clock=lambda: datetime(2027, 1, 14, 6, 30, tzinfo=TZ))
    call = {"call_id": "c1", "from_number": "+15550100001"}
    late.verify_caller(call, "1001", "1981-02-11", "2357")
    late.get_shift(call, "2027-01-14", "07:00")
    _, cid = late.log_call_off(call, "sick")
    late.dispatch_next(cid)
    st = store.snapshot()
    assert st["calloffs"][cid]["status"] == "escalated"
    assert [d["agent"] for d in dialer.calls] == ["a"]
    assert "escalation" in dialer.calls[0]["meta"]


def test_state_survives_a_server_restart(tmp_path, store, cfg, policy, dialer):
    from app.store import Store
    from tests.conftest import ANCHOR, NOW
    s1 = Store(store.data_dir, tmp_path / "st", TZ, ANCHOR)
    svc = ShiftService(s1, cfg, policy, dialer, clock=lambda: NOW)
    call = {"call_id": "c1", "from_number": "+15550100001"}
    svc.verify_caller(call, "1001", "1981-02-11", "2357")
    svc.get_shift(call, "2027-01-14", "07:00")
    svc.log_call_off(call, "sick")
    s2 = Store(store.data_dir, tmp_path / "st", TZ, ANCHOR)  # "restart": new objects, same files
    assert len(s2.snapshot()["calloffs"]) == 1


def test_late_accept_after_shift_is_filled_is_refused_politely(client, service):
    r = call_off(client)
    fn(client, "accept_shift", {}, call_id="call_1")
    # a stale offer from an earlier attempt (e.g. a Level 3 callback) tries to accept
    with service.store.transaction() as st:
        st["offers"]["old_call"] = {"call_id": "old_call", "calloff_id": r["calloff_id"], "staff_id": "S011",
                                    "name": "Maria Santos", "rank": 2, "placed_at": "", "outcome": "voicemail",
                                    "detail": ""}
    out = fn(client, "accept_shift", {}, call_id="old_call").json()
    assert out["booked"] is False and "covered" in out["say"]
