"""End to end, without a phone: call-off -> ranked -> offers -> booking."""
from tests.conftest import fn

GOOD = {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}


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
        if dialer.calls[-1]["agent"] == "agent_sup" or len(dialer.calls) == before:
            break
        n += 1
    st = service.store.snapshot()
    assert next(iter(st["calloffs"].values()))["status"] == "escalated"
    assert st["escalations"] and dialer.calls[-1]["agent"] == "agent_sup"


def test_second_call_about_same_shift_hears_already_recorded(client, dialer):
    call_off(client)
    fn(client, "verify_caller", GOOD, call_id="second_call")
    assert fn(client, "get_shift", {"shift_date": "2027-01-14", "start_time": "07:00"},
              call_id="second_call").json()["found"]
    r = fn(client, "log_call_off", {"reason": "sick"}, call_id="second_call").json()
    assert "already" in r["say"] and len(dialer.calls) == 1
