"""Data access. Static data (roster, schedule) is read from data/*.json; everything
that changes while the system runs is kept in one state file, data/state/state.json.

This is deliberately simple: no database. A lock plus an atomic file replace keeps
the state file consistent while several webhook requests arrive at once.
To reset the demo, stop the server and delete the data/state folder.
"""
import json
import os
import threading
import uuid
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Iterator, Optional
from zoneinfo import ZoneInfo

from .models import Shift, Staff

EMPTY_STATE = {
    "verifications": {},   # call_id -> verification session
    "calloffs": {},        # calloff_id -> call-off record (with ranked list and offers)
    "offers": {},          # outbound call_id -> offer record
    "calls": {},           # call_id -> {direction, transcript, outcome, ...} for the dashboard
    "escalations": [],     # list of escalation records
    "seen_events": [],     # "event:call_id" keys, to ignore duplicate webhooks
    "shift_overrides": {}, # shift_id -> {"assigned_staff_id": ..., "status": ...}
    "employee_failures": {},  # employee_id -> [ISO times of failed verifications]
    "employee_locks": {},     # employee_id -> {"at", "reason"}; cleared by a supervisor
    "sms_outbox": [],         # every text sent (codes, confirmations); shown on the dashboard
    "security_alerts": [],    # inbound calls whose transcript contained a suspicious phrase
    "extra_shifts": [],       # held halves created when a shift is split for a partial pickup
    "swaps": [],              # completed shift swaps
}


def _hhmm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def resolve_shifts(raw: list[dict], anchor: date, tz: ZoneInfo) -> list[Shift]:
    """Turn day offsets ("day": 1, "start": "07:00") into real datetimes."""
    out = []
    for r in raw:
        day = anchor + timedelta(days=r["day"])
        start = datetime.combine(day, _hhmm(r["start"]), tz)
        end = datetime.combine(day, _hhmm(r["end"]), tz)
        if end <= start:  # overnight shift ends the next morning
            end += timedelta(days=1)
        out.append(Shift(
            id=r["id"], start=start, end=end, unit=r["unit"], role=r["role"],
            required_certifications=r.get("required_certifications", []),
            acuity=r.get("acuity", 1), assigned_staff_id=r.get("assigned_staff_id"),
        ))
    return out


class Store:
    def __init__(self, data_dir: Path, state_dir: Path, tz: ZoneInfo, anchor: Optional[date] = None):
        self.data_dir, self.state_dir, self.tz = Path(data_dir), Path(state_dir), tz
        self.anchor = anchor or datetime.now(tz).date()
        self.state_file = self.state_dir / "state.json"
        self._lock = threading.RLock()
        self.staff: list[Staff] = [Staff(**s) for s in json.loads((self.data_dir / "staff.json").read_text())]
        raw = json.loads((self.data_dir / "shifts.json").read_text())
        self._base_shifts = resolve_shifts(raw, self.anchor, tz)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        if not self.state_file.exists():
            self._write(json.loads(json.dumps(EMPTY_STATE)))

    # ---- state file -----------------------------------------------------------
    def _read(self) -> dict:
        state = json.loads(self.state_file.read_text())
        for k, v in EMPTY_STATE.items():
            state.setdefault(k, json.loads(json.dumps(v)))
        return state

    def _write(self, state: dict) -> None:
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, default=str))
        os.replace(tmp, self.state_file)  # atomic on Windows, macOS and Linux

    @contextmanager
    def transaction(self) -> Iterator[dict]:
        """Read state, let the caller change it, write it back. One writer at a time."""
        with self._lock:
            state = self._read()
            yield state
            self._write(state)

    def snapshot(self) -> dict:
        with self._lock:
            return self._read()

    # ---- roster and schedule -------------------------------------------------
    def staff_by_id(self, staff_id: str) -> Optional[Staff]:
        return next((s for s in self.staff if s.id == staff_id), None)

    def shifts(self, state: Optional[dict] = None) -> list[Shift]:
        """The schedule as it stands now: base schedule plus call-offs and bookings."""
        state = state or self.snapshot()
        overrides = state["shift_overrides"]
        out = []
        for sh in self._base_shifts + [Shift(**e) for e in state["extra_shifts"]]:
            o = overrides.get(sh.id)
            if o:  # start/end are stored as ISO text in the state file
                o = {k: datetime.fromisoformat(v) if k in ("start", "end") and isinstance(v, str) else v
                     for k, v in o.items()}
            out.append(sh.model_copy(update=o) if o else sh)
        return out

    def shift_by_id(self, shift_id: str, state: Optional[dict] = None) -> Optional[Shift]:
        return next((s for s in self.shifts(state) if s.id == shift_id), None)

    def pickup_times(self, state: Optional[dict] = None) -> dict[str, list[datetime]]:
        """When each person last picked up extra shifts (seed data plus live bookings)."""
        state = state or self.snapshot()
        out: dict[str, list[datetime]] = {}
        for s in self.staff:
            out[s.id] = [datetime.combine(self.anchor + timedelta(days=d), time(12), self.tz) for d in s.pickup_days]
        for c in state["calloffs"].values():
            if c.get("filled_by"):
                out.setdefault(c["filled_by"], []).append(datetime.fromisoformat(c["filled_at"]))
        return out

    def day_offset(self, d: date) -> int:
        return (d - self.anchor).days


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"
