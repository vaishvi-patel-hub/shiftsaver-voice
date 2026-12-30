"""End to end, without a phone: call-off -> ranked -> offers -> booking."""
from datetime import timedelta, timezone

import pytest

from tests.conftest import NOW, fn

GOOD = {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}


def test_dispatch_rechecks_rest_for_a_cached_pre_policy_candidate(service, dialer):
    call = {"call_id": "cached-policy", "from_number": service.store.staff_by_id("S001").phone}
    assert service.verify_caller(call, **GOOD)["verified"]
    assert service.get_shift(call, "2027-01-14", "07:00")["found"]
    result, calloff_id = service.log_call_off(call, "sick")
    assert result["logged"]
    with service.store.transaction() as state:
        co = state["calloffs"][calloff_id]
        co["ranked"].insert(0, {**co["ranked"][0], "staff_id": "S002", "name": "James Carter"})
    service.dispatch_next(calloff_id)
    co = service.store.snapshot()["calloffs"][calloff_id]
    assert "minimum 10h" in co["suppressed_candidates"]["S002"]["reason"]
    assert len(dialer.calls) == 1
    assert dialer.calls[0]["meta"]["staff_id"] == "S013"
    assert len(co["offer_call_ids"]) == 1


def call_off(client):
    fn(client, "verify_caller", GOOD)
    fn(client, "get_shift", {"shift_date": "2027-01-14", "start_time": "07:00"})
    return fn(client, "log_call_off", {"reason": "sick"}).json()


def webhook(client, event, call_id, **extra):
    return client.post("/webhooks/retell", json={"event": event, "call": {"call_id": call_id, **extra}})


def test_call_off_logs_and_dials_the_top_candidate_only(client, service, dialer):
    from tests.conftest import NOW

    r = call_off(client)
    assert r["logged"] is True
    assert len(dialer.calls) == 1                              # one at a time, not everyone at once
    top = service.store.snapshot()["calloffs"][r["calloff_id"]]["ranked"][0]["staff_id"]
    assert dialer.calls[0]["meta"]["staff_id"] == top
    assert dialer.calls[0]["vars"]["unit"] == "Memory Care"
    assert service.store.snapshot()["calls"]["call_1"]["recorded_at"] == NOW.isoformat()


def test_logging_twice_is_idempotent(client, dialer):
    call_off(client)
    r = fn(client, "log_call_off", {"reason": "sick"}).json()
    assert "already" in r["say"]
    assert len(dialer.calls) == 1


def test_call_off_speaks_a_short_code_and_repeats_the_same_one(client, dialer):
    first = call_off(client)
    code = first["confirmation_code"]
    assert len(code) == 4 and code.isdigit()
    assert " ".join(code) in first["say"]
    again = fn(client, "log_call_off", {"reason": "sick"}).json()
    assert again["confirmation_code"] == code and " ".join(code) in again["say"]


def test_decline_and_voicemail_move_down_the_list_then_yes_books(client, service, dialer):
    call_off(client)
    fn(client, "decline_shift", {"reason": "busy"}, call_id="call_1")
    webhook(client, "call_ended", "call_1", disconnection_reason="user_hangup")
    assert len(dialer.calls) == 2
    webhook(client, "call_ended", "call_2", disconnection_reason="voicemail_reached")
    assert len(dialer.calls) == 3
    r = fn(client, "accept_shift", {}, call_id="call_3").json()
    assert r["booked"] is True
    st = service.store.snapshot()
    co = next(iter(st["calloffs"].values()))
    assert co["status"] == "filled"
    assert [st["offers"][c]["outcome"] for c in co["offer_call_ids"]] == ["declined", "voicemail", "accepted"]
    shift = service.store.shift_by_id(co["shift_id"])
    assert shift.assigned_staff_id == co["filled_by"] and shift.status == "filled"
    webhook(client, "call_ended", "call_3", disconnection_reason="agent_hangup")
    assert len(dialer.calls) == 3                              # filled: nobody else is called


def test_duplicate_webhooks_are_ignored(client, dialer):
    call_off(client)
    webhook(client, "call_ended", "call_1", disconnection_reason="dial_no_answer")
    webhook(client, "call_ended", "call_1", disconnection_reason="dial_no_answer")
    assert len(dialer.calls) == 2


def test_webhook_records_time_when_retell_omits_timestamps(client, service):
    from tests.conftest import NOW

    webhook(client, "call_ended", "simulated", transcript="Test transcript")
    call = client.get("/api/state").json()["calls"]["simulated"]
    assert call["recorded_at"] == NOW.isoformat()
    assert call["transcript"] == "Test transcript"
    assert "start_timestamp" not in call


def test_webhook_preserves_actual_timestamps_and_first_recorded_time(client, service):
    from datetime import timedelta
    from tests.conftest import NOW

    start = int(NOW.timestamp() * 1000)
    webhook(client, "call_started", "real", start_timestamp=start)
    service.clock = lambda: NOW + timedelta(minutes=1)
    webhook(client, "call_ended", "real", end_timestamp=start + 60000, transcript="Done")
    call = client.get("/api/state").json()["calls"]["real"]
    assert call["start_timestamp"] == start
    assert call["end_timestamp"] == start + 60000
    assert call["recorded_at"] == NOW.isoformat()


def test_accepting_twice_is_safe(client):
    call_off(client)
    assert fn(client, "accept_shift", {}, call_id="call_1").json()["booked"]
    assert fn(client, "accept_shift", {}, call_id="call_1").json()["booked"]


def test_running_out_of_candidates_escalates_to_supervisor(client, service, dialer):
    call_off(client)
    n = 1
    while True:
        before = len(dialer.calls)
        webhook(client, "call_ended", f"call_{n}", disconnection_reason="dial_no_answer")
        if "escalation" in dialer.calls[-1]["meta"] or len(dialer.calls) == before:
            break
        n += 1
    st = service.store.snapshot()
    assert next(iter(st["calloffs"].values()))["status"] == "escalated"
    assert st["escalations"] and dialer.calls[-1]["agent"] == "agent_out"
    assert "alert_message" in dialer.calls[-1]["vars"]


def test_second_call_about_same_shift_hears_already_recorded(client, dialer):
    call_off(client)
    fn(client, "verify_caller", GOOD, call_id="second_call")
    assert fn(client, "get_shift", {"shift_date": "2027-01-14", "start_time": "07:00"},
              call_id="second_call").json()["found"]
    r = fn(client, "log_call_off", {"reason": "sick"}, call_id="second_call").json()
    assert "already" in r["say"] and len(dialer.calls) == 1


def test_decline_history_is_timestamped_and_idempotent(client, service):
    from datetime import timedelta
    from tests.conftest import NOW

    call_off(client)
    fn(client, "decline_shift", {"reason": "busy tonight"}, call_id="call_1")
    service.clock = lambda: NOW + timedelta(minutes=1)
    fn(client, "decline_shift", {"reason": "second attempt"}, call_id="call_1")
    offer = service.store.snapshot()["offers"]["call_1"]
    assert offer["declined_at"] == NOW.isoformat()
    assert offer["detail"] == "busy tonight"
    person = next(p for p in client.get("/api/staff").json() if p["id"] == offer["staff_id"])
    assert person["declined_offers"] == [offer]


def _record_offer_history(service, records):
    with service.store.transaction() as state:
        for index, (staff_id, outcome, calloff_id, at) in enumerate(records):
            call_id = f"past_{index}"
            state["offers"][call_id] = {
                "call_id": call_id, "staff_id": staff_id, "calloff_id": calloff_id,
                "placed_at": at.isoformat(), "declined_at": at.isoformat(),
                "outcome": outcome, "detail": ""}


@pytest.mark.parametrize("outcomes,same_calloff,at,suppressed", [
    (("declined", "declined"), False, NOW - timedelta(minutes=1), True),
    (("declined", "busy"), False, NOW - timedelta(minutes=1), False),
    (("declined", "no_answer"), False, NOW - timedelta(minutes=1), False),
    (("declined", "partial"), False, NOW - timedelta(minutes=1), False),
    (("declined", "declined"), True, NOW - timedelta(minutes=1), False),
    (("declined", "declined"), False, NOW.replace(hour=0) - timedelta(minutes=1), False),
    (("declined", "declined"), False, NOW + timedelta(minutes=1), False),
    (("declined", "declined"), False, NOW.astimezone(timezone.utc).replace(hour=2), False),
    (("declined", "declined"), False, NOW.astimezone(timezone.utc).replace(hour=6), True),
])
def test_daily_decline_limit_uses_distinct_calloffs_and_local_decline_dates(
        client, service, dialer, outcomes, same_calloff, at, suppressed):
    _record_offer_history(service, [
        ("S013", outcome, f"old_co_{0 if same_calloff else index}", at)
        for index, outcome in enumerate(outcomes)])
    service.policy["dispatch"]["max_offers_per_calloff"] = 1
    result = call_off(client)
    assert dialer.calls[0]["meta"]["staff_id"] == ("S014" if suppressed else "S013")
    co = service.store.snapshot()["calloffs"][result["calloff_id"]]
    assert len(co["offer_call_ids"]) == 1
    assert ("S013" in co.get("suppressed_candidates", {})) is suppressed
    assert service.store.snapshot()["offers"]["call_1"]["rank"] == 1


def test_declines_are_rechecked_before_each_dispatch(client, service, dialer):
    result = call_off(client)
    _record_offer_history(service, [
        ("S014", "declined", f"other_co_{index}", NOW) for index in range(2)])
    service.policy["dispatch"]["max_offers_per_calloff"] = 2
    fn(client, "decline_shift", {"reason": "busy"}, call_id="call_1")
    webhook(client, "call_ended", "call_1", disconnection_reason="user_hangup")
    assert [call["meta"]["staff_id"] for call in dialer.calls] == ["S013", "S009"]
    co = service.store.snapshot()["calloffs"][result["calloff_id"]]
    assert "S014" in co["suppressed_candidates"]
    assert service.store.snapshot()["offers"]["call_2"]["rank"] == 2


def test_legacy_declines_use_placed_time_with_warning(client, service, dialer, caplog):
    _record_offer_history(service, [
        ("S013", "declined", f"other_co_{index}", NOW) for index in range(2)])
    with service.store.transaction() as state:
        for offer in state["offers"].values():
            offer.pop("declined_at")
    call_off(client)
    assert dialer.calls[0]["meta"]["staff_id"] == "S014"
    assert "has no declined_at; using placed_at" in caplog.text


def test_suppressed_no_answer_candidate_is_not_retried(client, service, dialer):
    result = call_off(client)
    with service.store.transaction() as state:
        co = state["calloffs"][result["calloff_id"]]
        co["ranked"] = co["ranked"][:1]
    _record_offer_history(service, [
        ("S013", "declined", f"other_co_{index}", NOW) for index in range(2)])
    webhook(client, "call_ended", "call_1", disconnection_reason="dial_no_answer")
    assert len(dialer.calls) == 2
    assert "escalation" in dialer.calls[-1]["meta"]
    co = service.store.snapshot()["calloffs"][result["calloff_id"]]
    assert co["status"] == "escalated" and co["retry_done"]
    assert co["suppressed_candidates"]["S013"]["reason"]


def test_all_candidates_suppressed_escalates_without_shift_offer(service, dialer):
    shift = service.store.shift_by_id("SH040")
    with service.store.transaction() as state:
        cid = service._new_calloff(state, shift, "S001", "sick", None, NOW)
        state["calloffs"][cid]["ranked"] = state["calloffs"][cid]["ranked"][:2]
    _record_offer_history(service, [
        (staff_id, "declined", f"other_co_{index}", NOW)
        for staff_id in ("S013", "S014") for index in range(2)])
    assert service.dispatch_next(cid) is None
    assert len(dialer.calls) == 1 and "escalation" in dialer.calls[0]["meta"]
    co = service.store.snapshot()["calloffs"][cid]
    assert co["status"] == "escalated" and co["offer_call_ids"] == []


def test_daily_declines_survive_restart_and_reset_at_midnight(service, dialer):
    from app.store import Store

    before_midnight = NOW.replace(hour=0) - timedelta(minutes=1)
    _record_offer_history(service, [
        ("S013", "declined", f"other_co_{index}", before_midnight) for index in range(2)])
    original = service.store
    service.store = Store(original.data_dir, original.state_dir, original.tz, original.anchor)
    service.clock = lambda: before_midnight
    with service.store.transaction() as state:
        cid = service._new_calloff(state, service.store.shift_by_id("SH040", state),
                                   "S001", "sick", None, before_midnight)
    service.dispatch_next(cid)
    assert dialer.calls[0]["meta"]["staff_id"] == "S014"
    service.clock = lambda: NOW.replace(hour=0)
    with service.store.transaction() as state:
        cid = service._new_calloff(state, service.store.shift_by_id("SH041", state),
                                   "S001", "sick", None, service.clock())
        co = state["calloffs"][cid]
        co["ranked"] = [candidate for candidate in co["ranked"] if candidate["staff_id"] == "S013"]
        assert co["ranked"]
    service.dispatch_next(cid)
    assert dialer.calls[-1]["meta"]["staff_id"] == "S013"
