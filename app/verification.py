"""Is this really our caregiver?  Decided here, in code, never by the model.

Policy (config/policy.yaml), in the order a call goes through it:
  1. Employee lock: an employee ID with too many failures across calls is locked
     until a supervisor unlocks it. Stops slow guessing over many calls.
  2. Something they know: employee ID + date of birth + a 4-digit PIN.
     ID and date of birth are easy to find out; the PIN is private and stored hashed.
  3. Something they have: caller ID matching the number on file. Caller ID can be
     faked, so it is never enough alone. If it does not match (or the policy says
     "always"), a one-time code is texted to the number ON FILE, never to the caller.
  4. Something only they would know: they must STATE their shift. We never read
     their schedule to them before this passes.
  * Failures count per call (lock the call) and per employee (lock the ID).
  * Failure messages are identical whatever was wrong, so a caller learns nothing.

All state is stored server-side by Retell's call_id, so the LLM cannot
"skip the checks": log_call_off only works if THIS call passed every step.
"""
from datetime import datetime, timedelta
from typing import Callable, Optional

from .models import Shift, Staff
from .security import new_code, pin_matches


def normalise_phone(p: Optional[str]) -> str:
    digits = "".join(ch for ch in (p or "") if ch.isdigit())
    return digits[-10:]  # compare the last 10 digits (US numbers)


def normalise_dob(s: str) -> Optional[str]:
    """Accept 1981-02-11, 02/11/1981 or 1981/02/11. The LLM is told to send YYYY-MM-DD."""
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%m-%d-%Y"):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def new_session(call_id: str, from_number: str) -> dict:
    return {"call_id": call_id, "from_number": from_number, "status": "started",
            "staff_id": None, "employee_id": None, "shift_id": None, "failed_attempts": 0,
            "otp": None, "log": []}


# ------------------------------------------------------------------ employee-level lockout
def employee_locked(state: dict, employee_id: str) -> bool:
    return employee_id in state.setdefault("employee_locks", {})


def record_employee_failure(state: dict, employee_id: str, now: datetime, policy: dict) -> bool:
    """Count a failure against this employee ID. Returns True if it is now locked."""
    if not employee_id:
        return False
    rule = policy["verification"]["employee_lockout"]
    fails = state.setdefault("employee_failures", {}).setdefault(employee_id, [])
    fails.append(now.isoformat())
    cutoff = now - timedelta(hours=rule["window_hours"])
    fails[:] = [f for f in fails if datetime.fromisoformat(f) >= cutoff]
    if len(fails) >= rule["max_failures"]:
        state.setdefault("employee_locks", {})[employee_id] = {"at": now.isoformat(),
                                                               "reason": f"{len(fails)} failed verifications"}
        return True
    return False


def unlock_employee(state: dict, employee_id: str) -> None:
    state.setdefault("employee_locks", {}).pop(employee_id, None)
    state.setdefault("employee_failures", {}).pop(employee_id, None)


# ------------------------------------------------------------------ steps
def check_identity(session: dict, state: dict, staff: list[Staff], employee_id: str, dob: str, pin: str,
                   policy: dict, now: datetime, send_code: Callable[[str, str], None]) -> tuple[str, str]:
    """Factors 1-3. Returns (outcome, detail): outcome is 'ok', 'otp_sent', 'failed' or 'locked'."""
    v = policy["verification"]
    emp = employee_id.strip()
    if session["status"] == "locked":
        return "locked", ""
    if employee_locked(state, emp):
        session["log"].append(f"employee {emp} is locked")
        session["status"] = "locked"
        return "locked", "employee"
    person = next((s for s in staff if s.employee_id == emp), None)
    dob_ok = person is not None and normalise_dob(dob) == person.date_of_birth
    pin_ok = (not v["require_pin"]) or (person is not None and pin_matches(person.id, pin, person.pin_hash))
    active = person is not None and person.status == "active"
    callerid_ok = person is not None and normalise_phone(person.phone) == normalise_phone(session["from_number"])

    if not (person and dob_ok and pin_ok and active):
        return _fail(session, state, policy, now, emp,
                     f"identity failed (emp={emp!r}, dob_ok={dob_ok}, pin_ok={pin_ok}, active={active}, "
                     f"callerid_ok={callerid_ok})")

    session.update(staff_id=person.id, employee_id=emp)
    needs_code = v["otp"] == "always" or (v["otp"] == "on_caller_id_mismatch" and not callerid_ok)
    if needs_code:
        code = new_code(v["otp_length"])
        session["otp"] = {"code": code, "expires": (now + timedelta(minutes=v["otp_ttl_minutes"])).isoformat()}
        session["status"] = "otp_sent"
        session["log"].append(f"knowledge factors ok for {person.id}; code texted to number on file "
                              f"(caller ID match: {callerid_ok})")
        send_code(person.phone, code)
        return "otp_sent", person.first_name
    session["status"] = "identity_ok"
    session["log"].append(f"identity ok for {person.id} (caller ID match: {callerid_ok})")
    return "ok", person.first_name


def check_code(session: dict, state: dict, code: str, policy: dict, now: datetime) -> str:
    """Factor 3 when caller ID is not trusted. Returns 'ok', 'failed', 'expired' or 'locked'."""
    if session["status"] == "locked":
        return "locked"
    otp = session.get("otp")
    if session["status"] != "otp_sent" or not otp:
        return "failed"
    if now > datetime.fromisoformat(otp["expires"]):
        session["otp"] = None
        out, _ = _fail(session, state, policy, now, session["employee_id"], "code expired")
        return "locked" if out == "locked" else "expired"
    digits = "".join(ch for ch in code if ch.isdigit())
    if digits == otp["code"]:
        session.update(status="identity_ok", otp=None)
        session["log"].append("one-time code ok")
        return "ok"
    out, _ = _fail(session, state, policy, now, session["employee_id"], "wrong one-time code")
    return out


def check_shift(session: dict, schedule: list[Shift], shift_date: str, start_time: str,
                policy: dict, state: Optional[dict] = None, now: Optional[datetime] = None) -> tuple[bool, Optional[Shift]]:
    """Factor 4: they state the shift; we check it is really theirs."""
    if session["status"] not in ("identity_ok", "verified"):
        return False, None
    # The caller may correct herself ("actually, it's Thursday"): forget any earlier match first,
    # so a failed second attempt can never leave the first shift ready to be logged.
    session.update(status="identity_ok", shift_id=None)
    hhmm = start_time.strip().zfill(5)
    match = next((s for s in schedule
                  if s.assigned_staff_id == session["staff_id"] and s.status in ("scheduled", "open")
                  and s.start.date().isoformat() == shift_date.strip()
                  and s.start.strftime("%H:%M") == hhmm), None)
    if match:
        session.update(status="verified", shift_id=match.id)
        session["log"].append(f"shift {match.id} confirmed")
        return True, match
    _fail(session, state if state is not None else {}, policy, now or datetime.now(), None,
          f"shift not found ({shift_date} {start_time})", keep_status=True)
    return False, None


def _fail(session: dict, state: dict, policy: dict, now: datetime, employee_id: Optional[str], note: str,
          keep_status: bool = False) -> tuple[str, str]:
    session["failed_attempts"] += 1
    session["log"].append(note)
    emp_locked = record_employee_failure(state, employee_id, now, policy) if employee_id else False
    if emp_locked or session["failed_attempts"] >= policy["verification"]["max_failed_attempts"]:
        session["status"] = "locked"
        return "locked", "employee" if emp_locked else "call"
    if not keep_status and session["status"] == "otp_sent":
        pass  # still waiting for the right code
    return "failed", ""
