"""Who should we call, and in what order?  No LLM anywhere in this file.

Two stages, kept separate on purpose:
  1. hard_constraint_failure() -> pass/fail. Fail = not in the pool, no score buys you back.
  2. score_candidate()         -> weighted score over skill, fatigue, overtime, fairness.

rank_candidates() is a pure function: same shift, roster, schedule, time and config
always give the same answer. Every candidate carries a plain-English reason string.
"""
from datetime import date, datetime, timedelta
from typing import Optional, Sequence

from .config import load_yaml
from .models import Candidate, Excluded, Shift, Staff


# ---------------------------------------------------------------- helpers
def _overlap_hours(a_start, a_end, b_start, b_end) -> float:
    start, end = max(a_start, b_start), min(a_end, b_end)
    return max(0.0, (end - start).total_seconds() / 3600)


def _their_shifts(staff_id: str, schedule: list[Shift], exclude_id: str) -> list[Shift]:
    return sorted(
        (s for s in schedule if s.assigned_staff_id == staff_id and s.id != exclude_id and s.status != "open"),
        key=lambda s: s.start,
    )


def hours_in_window(shifts: list[Shift], start: datetime, end: datetime) -> float:
    return sum(_overlap_hours(s.start, s.end, start, end) for s in shifts)


def rest_before_and_after(shift: Shift, theirs: list[Shift]) -> tuple[Optional[float], Optional[float]]:
    """Hours between their previous shift's end and this start, and this end and their next start."""
    before = [s for s in theirs if s.end <= shift.start]
    after = [s for s in theirs if s.start >= shift.end]
    rb = (shift.start - before[-1].end).total_seconds() / 3600 if before else None
    ra = (after[0].start - shift.end).total_seconds() / 3600 if after else None
    return rb, ra


def consecutive_days_before(shift: Shift, theirs: list[Shift]) -> int:
    worked = {s.start.date() for s in theirs}
    n, d = 0, shift.start.date() - timedelta(days=1)
    while d in worked:
        n, d = n + 1, d - timedelta(days=1)
    return n


def rolling_week_hours(shift: Shift, theirs: list[Shift]) -> float:
    """Hours already worked/scheduled in the 7 days ending when this shift ends.
    (A simplification of a fixed payroll week; documented in the guide.)"""
    return hours_in_window(theirs, shift.end - timedelta(days=7), shift.end)


# ---------------------------------------------------------------- stage 1
def hard_constraint_failure(shift: Shift, person: Staff, schedule: list[Shift], cfg: dict,
                            anchor: date) -> Optional[str]:
    """Return a reason string if this person can NOT take the shift, else None."""
    hc = cfg["hard_constraints"]
    if person.status != "active":
        return "Not an active employee"
    if person.id == shift.assigned_staff_id:
        return "Is the person who called off"
    if person.role != shift.role:
        return f"Role is {person.role}; shift needs {shift.role}"
    missing = [c for c in shift.required_certifications if c not in person.certifications]
    if missing:
        return f"Missing certification: {', '.join(missing)}"
    if (shift.start.date() - anchor).days in person.unavailable_days:
        return "Marked unavailable that day (time off)"
    theirs = _their_shifts(person.id, schedule, shift.id)
    for s in theirs:
        if _overlap_hours(s.start, s.end, shift.start, shift.end) > 0:
            return f"Already working {s.unit} {s.start:%a %H:%M}-{s.end:%H:%M}"
    rb, ra = rest_before_and_after(shift, theirs)
    if rb is not None and rb < hc["min_rest_hours"]:
        rest = f"{rb:.2f}".rstrip("0").rstrip(".")
        return f"Only {rest}h rest before this shift (minimum {hc['min_rest_hours']}h)"
    if ra is not None and ra < hc["min_rest_hours"]:
        rest = f"{ra:.2f}".rstrip("0").rstrip(".")
        return f"Only {rest}h rest before their next shift (minimum {hc['min_rest_hours']}h)"
    cap = min(person.max_weekly_hours, hc["hard_weekly_cap_hours"])
    projected = rolling_week_hours(shift, theirs) + shift.hours
    if projected > cap:
        return f"Would reach {projected:.0f}h in 7 days (hard cap {cap:.0f}h)"
    return None


# ---------------------------------------------------------------- stage 2
def score_candidate(shift: Shift, person: Staff, schedule: list[Shift], now: datetime, cfg: dict,
                    pickups: list[datetime]) -> tuple[dict[str, float], list[str]]:
    """Each component is 0..1, where 1 is best. Returns (components, reason fragments)."""
    theirs = _their_shifts(person.id, schedule, shift.id)
    why: list[str] = [person.role]

    # Skill fit: role and certification are the floor; unit familiarity and acuity rank.
    knows_unit = shift.unit in person.units
    acuity_ok = person.max_acuity >= shift.acuity
    skill = 0.7 * (1.0 if knows_unit else 0.3) + 0.3 * (1.0 if acuity_ok else 0.5)
    why.append(f"knows {shift.unit}" if knows_unit else f"new to {shift.unit}")
    why.append("trained for this shift's acuity" if acuity_ok else "shift acuity exceeds their training")

    # Fatigue (1 = well rested).
    fc = cfg["fatigue"]
    h24 = hours_in_window(theirs, shift.start - timedelta(hours=24), shift.start)
    h48 = hours_in_window(theirs, shift.start - timedelta(hours=48), shift.start)
    streak = consecutive_days_before(shift, theirs)
    rb, _ = rest_before_and_after(shift, theirs)
    rest_pen = 0.0 if rb is None else max(0.0, 1 - rb / fc["comfortable_rest_hours"])
    penalties = [min(1, h24 / 16), min(1, h48 / 32), min(1, streak / fc["max_consecutive_days"]), rest_pen]
    fatigue = 1 - sum(penalties) / len(penalties)
    why.append("no recent shifts" if rb is None else f"{rb:.0f}h rest since last shift")
    if streak >= 3:
        why.append(f"{streak} days in a row")

    # Overtime: approaching the cap is a penalty (going over it was a hard constraint).
    oc = cfg["overtime"]
    week = rolling_week_hours(shift, theirs)
    projected = week + shift.hours
    cap = min(person.max_weekly_hours, cfg["hard_constraints"]["hard_weekly_cap_hours"])
    ot_hours = max(0.0, projected - oc["threshold_hours"])
    if ot_hours == 0:
        overtime = 1.0
        why.append(f"{week:.0f} of {cap:.0f}h this week, no OT")
    else:
        room = max(1.0, cap - oc["threshold_hours"])
        overtime = max(0.0, 0.6 - 0.6 * ot_hours / room)  # any OT drops below every no-OT option
        why.append(f"{week:.0f} of {cap:.0f}h this week, {ot_hours:.0f}h would be OT")

    # Fairness: whose turn is it?
    fa = cfg["fairness"]
    recent = [p for p in pickups if now - timedelta(days=fa["pickup_window_days"]) <= p <= now]
    under_hours = max(0.0, min(1.0, 1 - week / max(1.0, person.desired_weekly_hours)))
    fairness = 0.5 * under_hours + 0.5 * (1 - min(1.0, len(recent) / fa["pickups_for_full_penalty"]))
    why.append(f"{len(recent)} extra shifts in {fa['pickup_window_days']} days")

    comps = {"skill": round(skill, 3), "fatigue": round(fatigue, 3),
             "overtime": round(overtime, 3), "fairness": round(fairness, 3)}
    return comps, why


def rank_candidates(shift: Shift, staff: list[Staff], now: datetime, *,
                    schedule: Sequence[Shift] = (), cfg: Optional[dict] = None,
                    pickups: Optional[dict[str, list[datetime]]] = None,
                    anchor: Optional[date] = None) -> tuple[list[Candidate], list[Excluded]]:
    """Return (ranked candidates best-first, excluded people with reasons).

    The PDF contract is rank_candidates(shift, staff, now). The keyword-only extras are
    optional: the week's schedule (for rest, overlap and hours), recent pickups (fairness),
    a config override (default: config/ranking.yaml) and the day that day offsets count from.
    """
    cfg = cfg if cfg is not None else load_yaml("ranking.yaml")
    schedule = list(schedule)
    pickups = pickups or {}
    anchor = anchor or now.date()
    weights = cfg["weights"]
    total_w = sum(weights.values()) or 1.0
    ranked, excluded, tiebreak = [], [], {}
    for person in sorted(staff, key=lambda p: p.id):
        fail = hard_constraint_failure(shift, person, schedule, cfg, anchor)
        if fail:
            excluded.append(Excluded(staff_id=person.id, name=person.full_name, reason=fail))
            continue
        comps, why = score_candidate(shift, person, schedule, now, cfg, pickups.get(person.id, []))
        score = sum(weights[k] * comps[k] for k in weights) / total_w
        # Equal scores: whoever has had fewer recent extra shifts, then fewer hours this week, goes first.
        recent = [p for p in pickups.get(person.id, [])
                  if now - timedelta(days=cfg["fairness"]["pickup_window_days"]) <= p <= now]
        tiebreak[person.id] = (len(recent), rolling_week_hours(shift, _their_shifts(person.id, schedule, shift.id)))
        ranked.append(Candidate(staff_id=person.id, name=person.full_name, score=round(score, 4),
                                components=comps, reason="; ".join(why)))
    ranked.sort(key=lambda c: (-c.score, *tiebreak[c.staff_id], c.staff_id))  # id only as the last resort
    return ranked, excluded
