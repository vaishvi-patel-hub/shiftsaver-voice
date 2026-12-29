"""Level 3 (stretch): callback, cancel, swap, partial shift and retry-later."""
from datetime import timedelta

from app.ranking import hard_constraint_failure
from tests.conftest import ANCHOR, NOW, fn
from tests.test_flow import GOOD, call_off, webhook

DAY, MAYBE = "2027-01-14", "07:00"


def caller_for(service, staff_id):
    """Verified-identity credentials for a staff member, calling from the number on file."""
    p = service.store.staff_by_id(staff_id)
    pin = f"{(int(staff_id[1:]) * 2357) % 10000:04d}"
    return {"employee_id": p.employee_id, "date_of_birth": p.date_of_birth, "pin": pin}, p.phone


def verify_as(client, service, staff_id, call_id):
    creds, phone = caller_for(service, staff_id)
    r = fn(client, "verify_caller", creds, call_id=call_id, from_number=phone).json()
    assert r["verified"] is True, r
    return phone


def first_candidate(service):
    co = next(iter(service.store.snapshot()["calloffs"].values()))
    return co["ranked"][0]["staff_id"]


# ------------------------------------------------------------------ callback an hour later
def test_missed_offer_can_be_taken_by_calling_back(client, service, dialer):
    call_off(client)
    who = first_candidate(service)
    webhook(client, "call_ended", "call_1", disconnection_reason="voicemail_reached")
    verify_as(client, service, who, "cb_1")
    _, phone = caller_for(service, who)
    found = fn(client, "check_open_offer", {}, call_id="cb_1", from_number=phone).json()
    assert found["found"] and found["unit"] == "Memory Care"
    r = fn(client, "accept_callback_offer", {}, call_id="cb_1", from_number=phone).json()
    assert r["booked"] is True
    co = next(iter(service.store.snapshot()["calloffs"].values()))
    assert co["status"] == "filled" and co["filled_by"] == who


def test_callback_needs_verification_and_a_missed_offer(client, service):
    call_off(client)
    assert fn(client, "check_open_offer", {}, call_id="stranger").json()["found"] is False
    assert fn(client, "accept_callback_offer", {}, call_id="stranger").json()["booked"] is False
    who = first_candidate(service)  # offered, but still on the call (outcome pending, not missed)
    verify_as(client, service, who, "cb_2")
    _, phone = caller_for(service, who)
    assert fn(client, "check_open_offer", {}, call_id="cb_2", from_number=phone).json()["found"] is False


def test_callback_after_shift_filled_is_refused(client, service):
    call_off(client)
    who = first_candidate(service)
    webhook(client, "call_ended", "call_1", disconnection_reason="dial_no_answer")
    assert fn(client, "accept_shift", {}, call_id="call_2").json()["booked"]  # next person takes it
    verify_as(client, service, who, "cb_3")
    _, phone = caller_for(service, who)
    assert fn(client, "check_open_offer", {}, call_id="cb_3", from_number=phone).json()["found"] is False


# ------------------------------------------------------------------ changes their mind
def test_cancel_reopens_the_call_off_and_offers_it_to_the_next_person(client, service, dialer):
    call_off(client)
    who = first_candidate(service)
    fn(client, "accept_shift", {}, call_id="call_1")
    service.clock = lambda: NOW - timedelta(hours=8)  # 10 hours before the shift: before the cut-off
    verify_as(client, service, who, "cx_1")
    _, phone = caller_for(service, who)
    r = fn(client, "cancel_booking", {"shift_date": DAY, "start_time": MAYBE}, call_id="cx_1",
           from_number=phone).json()
    assert r["cancelled"] is True
    st = service.store.snapshot()
    co = next(iter(st["calloffs"].values()))
    assert st["offers"]["call_1"]["outcome"] == "withdrawn"
    assert len(dialer.calls) == 2 and dialer.calls[1]["meta"]["staff_id"] != who  # loop carried on
    assert service.store.shift_by_id(co["shift_id"]).status == "open"
    assert fn(client, "accept_shift", {}, call_id="call_2").json()["booked"]


def test_cancel_too_close_to_the_shift_escalates(client, service, dialer):
    call_off(client)  # clock is 5 a.m., shift at 7 a.m.: inside the 4-hour cut-off
    who = first_candidate(service)
    fn(client, "accept_shift", {}, call_id="call_1")
    verify_as(client, service, who, "cx_2")
    _, phone = caller_for(service, who)
    r = fn(client, "cancel_booking", {"shift_date": DAY, "start_time": MAYBE}, call_id="cx_2",
           from_number=phone).json()
    assert r["cancelled"] is False
    st = service.store.snapshot()
    assert st["escalations"] and next(iter(st["calloffs"].values()))["status"] == "filled"


def test_cannot_cancel_someone_elses_shift(client, service):
    call_off(client)
    fn(client, "accept_shift", {}, call_id="call_1")
    fn(client, "verify_caller", GOOD, call_id="maria")  # Maria did not pick this shift up
    r = fn(client, "cancel_booking", {"shift_date": DAY, "start_time": MAYBE}, call_id="maria").json()
    assert r["cancelled"] is False


# ------------------------------------------------------------------ partial shift
def test_partial_offer_splits_the_shift_and_ranks_only_the_rest(client, service, dialer):
    call_off(client)
    who = first_candidate(service)
    r = fn(client, "decline_shift", {"reason": "late start", "available_from": "11:00"}, call_id="call_1").json()
    assert r["partial_booked"] is True
    webhook(client, "call_ended", "call_1", disconnection_reason="agent_hangup")
    shifts = {s.id: s for s in service.store.shifts()}
    held, rest = shifts["SH040-P1"], shifts["SH040"]
    assert (held.assigned_staff_id, held.status, held.start.hour, held.end.hour) == (who, "filled", 11, 15)
    assert (rest.status, rest.start.hour, rest.end.hour) == ("open", 7, 11)
    assert len(dialer.calls) == 2 and dialer.calls[1]["meta"]["staff_id"] != who
    assert dialer.calls[1]["vars"]["end_time"] == "11:00 AM"        # the next person hears the short shift
    st = service.store.snapshot()
    assert st["offers"]["call_1"]["outcome"] == "partial"
    assert fn(client, "accept_shift", {}, call_id="call_2").json()["booked"]
    assert service.store.shift_by_id("SH040").status == "filled"
    assert service.store.shift_by_id("SH040").end.hour == 11         # filling keeps the shortened end


def test_unusable_partial_time_is_a_plain_decline(client, service, dialer):
    call_off(client)
    r = fn(client, "decline_shift", {"reason": "x", "available_from": "07:30"}, call_id="call_1").json()
    assert "partial_booked" not in r                                  # first half would be under 2 hours
    assert service.store.snapshot()["offers"]["call_1"]["outcome"] == "declined"
    assert not any(s.id.startswith("SH040-P") for s in service.store.shifts())


def test_held_half_can_be_given_back(client, service, dialer):
    call_off(client)
    who = first_candidate(service)
    fn(client, "decline_shift", {"reason": "late", "available_from": "11:00"}, call_id="call_1")
    webhook(client, "call_ended", "call_1", disconnection_reason="agent_hangup")
    service.clock = lambda: NOW - timedelta(hours=8)
    verify_as(client, service, who, "cx_3")
    _, phone = caller_for(service, who)
    r = fn(client, "cancel_booking", {"shift_date": DAY, "start_time": "11:00"}, call_id="cx_3",
           from_number=phone).json()
    assert r["cancelled"] is True
    assert service.store.shift_by_id("SH040-P1").status == "open"
    assert len(service.store.snapshot()["calloffs"]) == 2             # the held half got a call-off of its own


# ------------------------------------------------------------------ shift swap
def find_swap(service):
    shifts = service.store.shifts()
    me = service.store.staff_by_id("S001")
    cutoff = NOW + timedelta(hours=12)
    for a in (s for s in shifts if s.assigned_staff_id == "S001" and s.status == "scheduled" and s.start > cutoff):
        for b in (s for s in shifts if s.assigned_staff_id not in (None, "S001") and s.status == "scheduled"
                  and s.start > cutoff):
            other = service.store.staff_by_id(b.assigned_staff_id)
            ok_me = not hard_constraint_failure(b, me, [s for s in shifts if s.id != a.id], service.cfg, ANCHOR)
            ok_other = not hard_constraint_failure(a, other, [s for s in shifts if s.id != b.id], service.cfg, ANCHOR)
            if ok_me and ok_other:
                return a, b, other
    raise AssertionError("sample data has no valid swap pair")


def swap_args(a, b, other):
    return {"my_shift_date": f"{a.start:%Y-%m-%d}", "my_start_time": f"{a.start:%H:%M}",
            "other_employee_id": other.employee_id,
            "other_shift_date": f"{b.start:%Y-%m-%d}", "other_start_time": f"{b.start:%H:%M}"}


def test_swap_exchanges_both_shifts_and_texts_both_people(client, service):
    a, b, other = find_swap(service)
    fn(client, "verify_caller", GOOD, call_id="sw_1")
    r = fn(client, "swap_shifts", swap_args(a, b, other), call_id="sw_1").json()
    assert r["swapped"] is True
    assert service.store.shift_by_id(a.id).assigned_staff_id == other.id
    assert service.store.shift_by_id(b.id).assigned_staff_id == "S001"
    st = service.store.snapshot()
    assert len(st["swaps"]) == 1
    assert {m["kind"] for m in st["sms_outbox"]} == {"swap_confirmation"} and len(st["sms_outbox"]) == 2


def test_swap_refused_when_a_rule_would_break_and_reason_stays_private(client, service):
    a, b, other = find_swap(service)
    fn(client, "verify_caller", GOOD, call_id="sw_2")
    # swap a shift with a colleague whose role does not match (an LPN's shift) - find any failing pair
    shifts = service.store.shifts()
    me = service.store.staff_by_id("S001")
    bad = next(s for s in shifts if s.assigned_staff_id not in (None, "S001") and s.status == "scheduled"
               and s.start > NOW + timedelta(hours=12)
               and hard_constraint_failure(s, me, [x for x in shifts if x.id != a.id], service.cfg, ANCHOR))
    bad_owner = service.store.staff_by_id(bad.assigned_staff_id)
    r = fn(client, "swap_shifts", swap_args(a, bad, bad_owner), call_id="sw_2").json()
    assert r["swapped"] is False and bad_owner.first_name not in r["say"]
    assert service.store.shift_by_id(a.id).assigned_staff_id == "S001"


def test_swap_needs_a_verified_caller(client, service):
    a, b, other = find_swap(service)
    assert fn(client, "swap_shifts", swap_args(a, b, other), call_id="nobody").json()["swapped"] is False
    assert service.store.shift_by_id(a.id).assigned_staff_id == "S001"


# ------------------------------------------------------------------ retry later
def test_people_who_did_not_answer_are_tried_once_more_before_escalating(client, service, dialer):
    service.policy["dispatch"]["max_offers_per_calloff"] = 100
    call_off(client)
    n = 1
    while n < 200 and "escalation" not in dialer.calls[-1]["meta"]:
        webhook(client, "call_ended", f"call_{n}", disconnection_reason="dial_no_answer")
        n += 1
    st = service.store.snapshot()
    co = next(iter(st["calloffs"].values()))
    dialled = [c["meta"]["staff_id"] for c in dialer.calls if "staff_id" in c["meta"]]
    assert co["status"] == "escalated" and co["retry_done"] is True
    assert max(dialled.count(p) for p in set(dialled)) == 2           # once more, not forever


def test_declined_people_are_not_called_again(client, service, dialer):
    service.policy["dispatch"]["max_offers_per_calloff"] = 100
    call_off(client)
    n = 1
    while n < 200 and "escalation" not in dialer.calls[-1]["meta"]:
        fn(client, "decline_shift", {"reason": "no"}, call_id=f"call_{n}")
        webhook(client, "call_ended", f"call_{n}", disconnection_reason="user_hangup")
        n += 1
    dialled = [c["meta"]["staff_id"] for c in dialer.calls if "staff_id" in c["meta"]]
    assert len(dialled) == len(set(dialled))
