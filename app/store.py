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

from pydantic import ValidationError

from .models import Shift, Staff
from .ranking import hours_in_window


class DataError(ValueError):
    """The roster or schedule is malformed. The message says which record and what is wrong."""


def _check_staff(raw: list[dict]) -> list[Staff]:
    out, seen = [], {"id": set(), "employee_id": set()}
    for n, r in enumerate(raw, start=1):
        label = f"staff.json record {n} ({r.get('id', 'no id')})"
        try:
            s = Staff(**r)
        except ValidationError as exc:
            bad = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            raise DataError(f"{label}: {bad}") from None
        for key in seen:
            value = getattr(s, key)
            if value in seen[key]:
                raise DataError(f"{label}: duplicate {key} {value!r}")
            seen[key].add(value)
        if s.max_weekly_hours < s.desired_weekly_hours:
            raise DataError(f"{label}: max_weekly_hours ({s.max_weekly_hours}) is below "
                            f"desired_weekly_hours ({s.desired_weekly_hours})")
        out.append(s)
    return out


def _check_shifts(raw: list[dict], staff: list[Staff]) -> None:
    ids, people = set(), {s.id: s for s in staff}
    for n, r in enumerate(raw, start=1):
        label = f"shifts.json record {n} ({r.get('id', 'no id')})"
        missing = [k for k in ("id", "day", "start", "end", "unit", "role") if k not in r]
        if missing:
            raise DataError(f"{label}: missing {', '.join(missing)}")
        if r["id"] in ids:
            raise DataError(f"{label}: duplicate shift id")
        ids.add(r["id"])
        for k in ("start", "end"):
            try:
                _hhmm(r[k])
            except (ValueError, AttributeError):
                raise DataError(f"{label}: {k} {r[k]!r} is not a HH:MM time") from None
        if r["start"] == r["end"]:
            raise DataError(f"{label}: start and end are the same time")
        sid = r.get("assigned_staff_id")
        if sid and sid not in people:
            raise DataError(f"{label}: assigned to unknown staff id {sid!r}")
        if sid and people[sid].role != r["role"]:
            raise DataError(f"{label}: needs {r['role']} but {sid} is a {people[sid].role}")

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
        self.events_file = self.state_dir / "call_events.jsonl"
        self.staff: list[Staff] = _check_staff(self._with_local_phones(self._load_json("staff.json")))
        raw = self._load_json("shifts.json")
        _check_shifts(raw, self.staff)
        self._base_shifts = resolve_shifts(raw, self.anchor, tz)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        if not self.state_file.exists() or self.state_file.stat().st_size == 0:
            self._write(json.loads(json.dumps(EMPTY_STATE)))

    def _with_local_phones(self, raw: list[dict]) -> list[dict]:
        """Optional, gitignored data/staff.local.json: {"S001": "+1...", ...}. Real test phones live there
        so the committed roster only ever holds fictional numbers."""
        path = self.data_dir / "staff.local.json"
        if not path.exists():
            return raw
        try:
            phones = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            raise DataError(f"staff.local.json is not valid JSON (line {exc.lineno}): {exc.msg}") from None
        if not isinstance(phones, dict):
            raise DataError('staff.local.json must look like {"S001": "+15551234567"}')
        unknown = set(phones) - {r.get("id") for r in raw}
        if unknown:
            raise DataError(f"staff.local.json names unknown staff ids: {sorted(unknown)}")
        return [{**r, "phone": phones[r["id"]]} if r.get("id") in phones else r for r in raw]

    def append_event(self, kind: str, **fields) -> None:
        """Append-only call-event log (one JSON object per line). Never read back by the app."""
        record = {"at": datetime.now(self.tz).isoformat(), "kind": kind, **fields}
        with self._lock, self.events_file.open("a") as f:
            f.write(json.dumps(record, default=str) + "\n")

    def read_events(self) -> list[dict]:
        if not self.events_file.exists():
            return []
        with self._lock:
            lines = self.events_file.read_text().splitlines()
        return [json.loads(x) for x in lines if x.strip()]

    def _load_json(self, name: str) -> list[dict]:
        try:
            data = json.loads((self.data_dir / name).read_text())
        except json.JSONDecodeError as exc:
            raise DataError(f"{name} is not valid JSON (line {exc.lineno}): {exc.msg}") from None
        if not isinstance(data, list):
            raise DataError(f"{name} must be a list of records")
        return data

    # ---- state file -----------------------------------------------------------
    def _read(self) -> dict:
        raw = self.state_file.read_text()
        state = json.loads(raw) if raw.strip() else json.loads(json.dumps(EMPTY_STATE))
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

    def work_summary(self, staff_id: str, now: datetime, state: Optional[dict] = None) -> dict:
        """Synthetic worked hours are elapsed scheduled time, not time-clock punches."""
        local_now = now.astimezone(self.tz)
        week_start = datetime.combine(local_now.date() - timedelta(days=local_now.weekday()), time(), self.tz)
        theirs = [s for s in self.shifts(state)
                  if s.assigned_staff_id == staff_id and s.status != "open"]
        last_end = max((s.end for s in theirs if s.end <= local_now), default=None)
        return {"last_clock_out": last_end.isoformat() if last_end is not None else None,
                "hours_worked_this_week": round(hours_in_window(theirs, week_start, local_now), 2)}

    def day_offset(self, d: date) -> int:
        return (d - self.anchor).days


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"
