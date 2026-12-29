"""Pin down the ranking behaviour we want. If you change the weights and a test breaks,
decide whether the test or the weights are wrong — do not just delete the test."""
import copy

from app.ranking import rank_candidates
from tests.conftest import ANCHOR, CALLOFF_SHIFT, NOW


def rank(store, cfg, **kw):
    shift = store.shift_by_id(CALLOFF_SHIFT)
    return rank_candidates(shift, store.staff, NOW, schedule=store.shifts(), cfg=cfg,
                           pickups=kw.get("pickups", store.pickup_times()), anchor=ANCHOR)


def ids(cands):
    return [c.staff_id for c in cands]


def test_hard_constraints_exclude_the_right_people_for_the_right_reasons(store, cfg):
    _, excluded = rank(store, cfg)
    reasons = {e.staff_id: e.reason for e in excluded}
    assert set(reasons) == {"S001", "S004", "S005", "S006", "S007", "S008", "S012"}
    assert "called off" in reasons["S001"]
    assert "hard cap" in reasons["S004"]
    assert "Role is LPN" in reasons["S005"]
    assert "Dementia Care" in reasons["S006"]
    assert "Already working" in reasons["S007"]
    assert "unavailable" in reasons["S008"]
    assert "active" in reasons["S012"]


def test_ranking_is_deterministic(store, cfg):
    a, _ = rank(store, cfg)
    b, _ = rank(store, cfg)
    assert [c.model_dump() for c in a] == [c.model_dump() for c in b]


def test_tired_but_legal_worker_ranks_below_rested_colleagues(store, cfg):
    ranked, _ = rank(store, cfg)
    order = ids(ranked)
    assert "S002" in order                                   # 8h rest is legal...
    assert order.index("S002") > order.index("S009")         # ...but he should not be first
    assert order.index("S002") > order.index("S011")


def test_overtime_is_a_penalty_not_an_exclusion(store, cfg):
    ranked, _ = rank(store, cfg)
    aisha = next(c for c in ranked if c.staff_id == "S003")
    assert aisha.components["overtime"] < 1.0
    assert "OT" in aisha.reason
    assert ids(ranked).index("S003") > ids(ranked).index("S009")


def test_fairness_spreads_extra_shifts(store, cfg):
    with_history, _ = rank(store, cfg)
    pickups = store.pickup_times()
    pickups["S009"] = []                                     # pretend Emily never picked up extras
    without_history, _ = rank(store, cfg, pickups=pickups)
    before = next(c for c in with_history if c.staff_id == "S009").score
    after = next(c for c in without_history if c.staff_id == "S009").score
    assert after > before


def test_stricter_rest_rule_removes_the_tired_worker(store, cfg):
    strict = copy.deepcopy(cfg)
    strict["hard_constraints"]["min_rest_hours"] = 10
    ranked, excluded = rank(store, strict)
    assert "S002" not in ids(ranked)
    assert any(e.staff_id == "S002" and "rest" in e.reason for e in excluded)


def test_weights_live_in_config(store, cfg):
    no_skill = copy.deepcopy(cfg)
    no_skill["weights"]["skill"] = 0
    normal, _ = rank(store, cfg)
    changed, _ = rank(store, no_skill)
    assert ids(changed).index("S010") < ids(normal).index("S010")  # the new hire moves up


def test_every_candidate_has_a_reason(store, cfg):
    ranked, _ = rank(store, cfg)
    assert ranked and all(c.reason for c in ranked)


# ---- one test per hard constraint, on a minimal synthetic roster -------------------------
import time
from datetime import timedelta

import pytest

from app.models import Shift, Staff
from app.ranking import hard_constraint_failure


def _person(**kw):
    base = dict(id="P1", employee_id="9", first_name="Pat", last_name="One", phone="+15550100099",
                date_of_birth="1990-01-01", role="CNA", certifications=["Dementia Care"], units=["Memory Care"],
                acuity_level=3, desired_weekly_hours=40, max_weekly_hours=48, hourly_rate=20.0)
    return Staff(**{**base, **kw})


def _shift(sid="T", start=NOW + timedelta(hours=2), hours=8, staff=None, **kw):
    base = dict(id=sid, start=start, end=start + timedelta(hours=hours), unit="Memory Care", role="CNA",
                required_certifications=["Dementia Care"], acuity=3, assigned_staff_id=staff)
    return Shift(**{**base, **kw})


TARGET = _shift("TARGET", staff="CALLER")


@pytest.mark.parametrize("person,schedule,expected", [
    (_person(status="inactive"), [], "active"),
    (_person(id="CALLER"), [], "called off"),
    (_person(role="LPN"), [], "Role is LPN"),
    (_person(certifications=[]), [], "Dementia Care"),
    (_person(unavailable_days=[0]), [], "unavailable"),
    (_person(), [_shift("X", start=TARGET.start + timedelta(hours=4), staff="P1")], "Already working"),
    (_person(), [_shift("X", start=TARGET.start - timedelta(hours=14), staff="P1")], "rest before this"),
    (_person(), [_shift("X", start=TARGET.end + timedelta(hours=4), staff="P1")], "rest before their next"),
    (_person(max_weekly_hours=60),
     [_shift(f"X{i}", start=TARGET.start - timedelta(days=i), hours=12, staff="P1") for i in range(1, 6)],
     "hard cap"),
], ids=["inactive", "caller", "role", "cert", "time_off", "overlap", "rest_before", "rest_after", "cap"])
def test_each_hard_constraint_excludes(cfg, person, schedule, expected):
    reason = hard_constraint_failure(TARGET, person, schedule, cfg, NOW.date())
    assert reason and expected in reason


def test_identical_candidates_are_separated_by_fairness_not_list_order(cfg):
    a, b = _person(id="PA", first_name="A"), _person(id="PB", first_name="B")
    pickups = {"PA": [NOW - timedelta(days=1)], "PB": []}   # same score inputs except history is tied below
    cfg2 = {**cfg, "fairness": {**cfg["fairness"], "pickups_for_full_penalty": 10**9}}  # score cannot see it
    for roster in ([a, b], [b, a]):
        ranked, _ = rank_candidates(TARGET, roster, NOW, cfg=cfg2, pickups=pickups, anchor=NOW.date())
        assert [c.staff_id for c in ranked] == ["PB", "PA"]   # fewer recent pickups goes first


def test_reason_reads_like_a_supervisors_note(store, cfg):
    ranked, _ = rank(store, cfg)
    r = next(c for c in ranked if c.staff_id == "S009").reason
    assert r.startswith("CNA;") and "knows Memory Care" in r and "of 48h this week" in r


def test_full_roster_ranks_within_50ms(cfg):
    roster = [_person(id=f"P{i:03d}") for i in range(200)]
    start = time.perf_counter()
    rank_candidates(TARGET, roster, NOW, cfg=cfg, anchor=NOW.date())
    assert time.perf_counter() - start < 0.05


def test_matches_the_pdf_signature(store):
    shift = store.shift_by_id(CALLOFF_SHIFT)
    ranked, _ = rank_candidates(shift, store.staff, NOW, anchor=ANCHOR)   # no schedule: only the filter and static scores
    assert ranked


def _order(store, cfg, shift_id):
    ranked, excluded = rank_candidates(store.shift_by_id(shift_id), store.staff, NOW, schedule=store.shifts(),
                                       cfg=cfg, pickups=store.pickup_times(), anchor=ANCHOR)
    return ids(ranked), ids_of(excluded)


def ids_of(excluded):
    return [e.staff_id for e in excluded]


def test_scenario_1_memory_care_call_off(store, cfg):
    order, _ = _order(store, cfg, CALLOFF_SHIFT)
    assert order == ["S013", "S014", "S009", "S011", "S002", "S003", "S010"]


def test_scenario_2_assisted_living_experience_beats_a_tired_regular(store, cfg):
    order, _ = _order(store, cfg, "SH041")
    assert order[:2] == ["S010", "S006"] and order.index("S003") < order.index("S002")


def test_scenario_3_nobody_eligible_returns_empty_list_with_reasons(store, cfg):
    order, excluded = _order(store, cfg, "SH042")
    assert order == [] and len(excluded) == 14


# Day 2: pin down the boundaries of the existing configurable demonstration policy.
@pytest.mark.parametrize("gap,eligible", [(7.99, False), (8.0, True), (12.0, True)])
@pytest.mark.parametrize("side", ["before", "after"])
def test_minimum_rest_boundary(cfg, gap, eligible, side):
    person = _person()
    if side == "before":
        previous_start = TARGET.start - timedelta(hours=gap + 8)
        scheduled = _shift("PREV", start=previous_start, staff=person.id)
    else:
        scheduled = _shift("NEXT", start=TARGET.end + timedelta(hours=gap), staff=person.id)
    ranked, omitted = rank_candidates(TARGET, [person], NOW, schedule=[scheduled],
                                      cfg=cfg, anchor=NOW.date())
    assert bool(ranked) is eligible
    assert bool(omitted) is not eligible
    if omitted:
        assert "rest" in omitted[0].reason


def test_rest_gap_fatigue_penalty_ends_at_comfortable_rest(cfg):
    from app.ranking import score_candidate
    person = _person()
    def fatigue(gap):
        previous = _shift("PREV", start=TARGET.start - timedelta(hours=gap + 8),
                          staff=person.id)
        return score_candidate(TARGET, person, [previous], NOW, cfg, [])[0]["fatigue"]
    assert fatigue(8) < fatigue(12)
    assert fatigue(12) == fatigue(13)


def test_hourly_rate_is_not_a_ranking_input(cfg):
    cheap = _person(hourly_rate=10.0)
    expensive = _person(hourly_rate=50.0)
    a, _ = rank_candidates(TARGET, [cheap], NOW, cfg=cfg)
    b, _ = rank_candidates(TARGET, [expensive], NOW, cfg=cfg)
    assert a[0].score == b[0].score
    assert a[0].components == b[0].components


def test_lower_acuity_is_explained_without_changing_eligibility(store, cfg):
    ranked, _ = rank(store, cfg)
    person = next(c for c in ranked if c.staff_id == "S011")
    assert "acuity capability 2, shift requires 3" in person.reason
    assert person.components["skill"] == 0.85
