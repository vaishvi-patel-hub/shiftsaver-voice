"""Attack and edge cases for caller verification, beyond the basics in test_verification.py."""
from app import retell_client
from app.config import settings
from tests.conftest import fn

MARIA = {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}
TOMORROW_7 = {"shift_date": "2027-01-14", "start_time": "07:00"}


def test_guessing_employee_ids_locks_the_call(client, service):
    fn(client, "verify_caller", {"employee_id": "1000", "date_of_birth": "1981-02-11", "pin": "2357"})
    r = fn(client, "verify_caller", {"employee_id": "1002", "date_of_birth": "1981-02-11", "pin": "2357"}).json()
    assert r["locked"] is True
    assert service.store.snapshot()["escalations"]


def test_failure_message_never_says_which_detail_was_wrong(client):
    wrong_dob = fn(client, "verify_caller", {"employee_id": "1001", "date_of_birth": "1990-01-01"},
                   call_id="a").json()["say"]
    wrong_id = fn(client, "verify_caller", {"employee_id": "9999", "date_of_birth": "1981-02-11", "pin": "2357"},
                  call_id="b").json()["say"]
    assert wrong_dob == wrong_id                      # identical, so the caller learns nothing
    assert "maria" not in wrong_dob.lower()


def test_former_employee_cannot_verify(client):
    # Tom Santos (S012) is inactive and shares a household phone with Maria Santos (S011)
    r = fn(client, "verify_caller", {"employee_id": "1012", "date_of_birth": "1992-04-12", "pin": "8284"},
           from_number="+15550100011").json()
    assert r["verified"] is False


def test_shared_household_phone_still_identifies_the_right_person(client):
    r = fn(client, "verify_caller", {"employee_id": "1011", "date_of_birth": "1991-03-11", "pin": "5927"},
           from_number="+15550100011").json()
    assert r["verified"] is True and r["first_name"] == "Maria"


def test_cannot_call_off_a_colleagues_shift(client):
    fn(client, "verify_caller", MARIA)
    # day after tomorrow 07:00 Memory Care belongs to Maria Santos, not Maria Lopez
    r = fn(client, "get_shift", {"shift_date": "2027-01-15", "start_time": "07:00"}).json()
    assert r["found"] is False
    r = fn(client, "get_shift", {"shift_date": "2027-01-16", "start_time": "07:00"}).json()  # her own
    assert r["found"] is True


def test_verification_does_not_carry_over_to_another_call(client, dialer):
    fn(client, "verify_caller", MARIA, call_id="call_A")
    fn(client, "get_shift", TOMORROW_7, call_id="call_A")
    r = fn(client, "log_call_off", {"reason": "x"}, call_id="call_B").json()
    assert r["logged"] is False and dialer.calls == []


def test_common_date_formats_are_accepted(client):
    r = fn(client, "verify_caller", {"employee_id": "1001", "date_of_birth": "02/11/1981", "pin": "2357"}).json()
    assert r["verified"] is True


def test_caller_id_formats_are_normalised(client):
    r = fn(client, "verify_caller", MARIA, from_number="(555) 010-0001").json()
    assert r["verified"] is True


def test_unknown_function_is_404(client):
    r = client.post("/functions/delete_everything", json={"name": "x", "call": {}, "args": {}})
    assert r.status_code == 404


def test_unsigned_requests_are_refused_when_signature_checking_is_on(client, monkeypatch):
    monkeypatch.setattr(settings, "verify_signature", True)
    r = client.post("/functions/verify_caller", json={"name": "verify_caller", "call": {}, "args": MARIA})
    assert r.status_code == 401
    monkeypatch.setattr(retell_client, "verify_signature", lambda body, sig: True)
    r = fn(client, "verify_caller", MARIA)
    assert r.status_code == 200


def test_numbers_outside_the_allowlist_are_never_dialled(monkeypatch):
    monkeypatch.setattr(settings, "dry_run", False)
    monkeypatch.setattr(settings, "allowed_dial_numbers", ["+15550100009"])
    monkeypatch.setattr(settings, "dial_redirect_to", "")
    try:
        retell_client.place_call("+19998887777", "agent", {}, {})
        assert False, "should have been blocked"
    except retell_client.DialBlocked:
        pass
