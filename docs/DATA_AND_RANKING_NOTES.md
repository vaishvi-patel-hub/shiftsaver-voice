# Data, awkward cases, ranking scenarios and weights

Test scenario: "today" is day 0, the call-off is S001 Maria Lopez's Memory Care shift tomorrow 07:00-15:00 (CNA, needs Dementia Care), clock 05:00.

## Awkward cases and expected outcome

| # | Case | Person | Expected |
|---|------|--------|----------|
| 1 | Scheduled shift ends 23:00, "available" at 07:00 | S002 James | Eligible under the current 8h demo minimum but ranked below rested colleagues |
| 2 | Already at 40h, this shift would be overtime | S003 Aisha | Eligible; overtime component decreases relative to no-OT options; reason says "OT" |
| 3 | 56h this week, shift would pass the 60h cap | S004 Robert | Excluded: "hard cap" |
| 4 | Wrong role (LPN for a CNA shift) | S005 Priya | Excluded: role |
| 5 | Missing Dementia Care certification | S006 Daniel | Excluded: certification |
| 6 | Already working another unit at the same time | S007 Grace | Excluded: "Already working" |
| 7 | Approved time off | S008 Luis | Excluded: unavailable |
| 8 | Ideal on paper but picked up 3 extras recently | S009 Emily | Eligible; fairness lowers her score |
| 9 | Inactive employee | S012 Tom | Excluded, never called |
| 10 | Same first name as the caller; shares a phone with S012 | S011 Maria Santos | Must not be confused with S001 in verification |
| 11 | Two candidates identical on every factor | S013 Noor and S014 Omar Haddad (same role, skills, hours, schedule, no pickups); also `test_identical_candidates_...` | Ordered by fewer recent pickups, then fewer hours this week, then id as the last resort; never by list order. S013 ranks first every time, deterministically |
| 12 | Same call-off or booking arrives twice | any | One call-off, one booking (`log_call_off`, `accept_shift`) |
| 13 | Malformed roster or schedule | `tests/test_data.py` | `DataError` naming the file, record and problem |

## Why these caregiver fields
- Ranker: `role`, `certifications`, `units`, `acuity_level` (skill); `desired_weekly_hours`, `max_weekly_hours` (overtime, fairness); `unavailable_days`, `pickup_days` (eligibility, fairness); the schedule gives rest and fatigue.
- Verification: `employee_id`, `date_of_birth`, `pin_hash`, `phone` (caller ID hint and where codes go), `status`.
- Dashboard: names, `notes`, `units`.
- Left out: address, SSN, pay history. Nothing reads them, and every extra field is data to leak. `hourly_rate` is kept only for overtime cost display.

## Why these weights (skill 0.35, fatigue 0.30, overtime 0.20, fairness 0.15)
- Skill first: a resident-safety question, and role/certification are already hard filters, so this only ranks unit familiarity and acuity.
- Fatigue next: a tired caregiver is a safety risk, but the hard rest rule already removes the worst cases.
- Overtime: projected scheduled overtime reduces its component; the overall weighted order also depends on skill, fatigue and fairness.
- Fairness is lowest as a score weight so it cannot override safety, but it is also the tiebreaker, so the same three people do not always win.

## Three ranking scenarios (pinned in `tests/test_ranking.py`)
Clock: fixed test anchor 2027-01-13 at 05:00 ET, with SH040 on the next day. This is synthetic test time, not the actual demonstration date.

1. **Memory Care call-off (SH040, CNA, Dementia Care).** Order: S013, S014, S009, S011, S002, S003, S010.
   - The Haddad twins lead: certified, knows the unit, rested 40h, 16 of 48h, no recent pickups.
   - S009 Emily is just as qualified but is third because of 3 extra shifts in 14 days (fairness).
   - S011 knows Memory Care but has lower acuity capability. S002 meets the demo minimum but has only 8h scheduled rest and on a 4th day in a row.
   - S003 would be in overtime, which reduces her score; in this scenario she follows the higher-scoring S002, but is above S010. S010 is new to Memory Care and last.
   - Excluded: S001 (the caller), S004 (64h > 60h cap), S005 (LPN), S006 (no certification), S007 (working elsewhere), S008 (time off), S012 (inactive).
2. **Assisted Living call-off (SH041, CNA, acuity 1).** Order starts S010, S006, then the twins.
   - The two people who know Assisted Living and are rested come first. Kevin has only 8 of 40h, so fairness helps him too.
   - S003 knows the unit but still sits below the rested twins because of overtime. She does rank above tired S002.
   - Shows skill fit mattering more on the unit that fits, not just on Memory Care.
3. **Skilled Nursing LPN call-off (SH042).** Nobody is eligible: the only other LPN is the caller. The result is an empty list with a reason for each of the 14 exclusions, so the supervisor sees why and can escalate.

## Derived rest, hours and identifiers — Day 2 clarification

- **Source of truth:** `data/shifts.json` plus recorded schedule changes from `Store.shifts()`. The dataset has scheduled start/end times, not actual clock-in/out timestamps. Rest and hours are schedule-based estimates. Do not create a separate manually maintained counter, or label these values as actual hours worked.
- **Rest:** `rest_before_and_after()` calculates the gap from the previous scheduled shift ending to the replacement shift starting, and from the replacement ending to the next scheduled shift starting. Overlaps are checked separately. The current demo config excludes gaps below 8 hours, allows exactly 8 hours, and applies a prior-rest fatigue penalty below the comfortable 12-hour gap. At 12 hours the gap-specific penalty is zero; other fatigue factors remain. The threshold is configurable and must be confirmed by the team; it is not a claim about applicable labor law or a production facility policy.
- **Hours:** `rolling_week_hours()` sums scheduled overlap within the rolling seven days ending at the offered shift's end. The target shift is excluded from that sum; its length is added to calculate projected hours. The maximum is the smaller of the caregiver-specific and community limits. The 40-hour overtime threshold is a demo scoring assumption, not payroll adjudication. The reason string's "of Nh this week" refers to scheduled hours before accepting the target shift.
- **Identifiers:** `id` (S001) is the internal stable staff key, used by assignments, candidate outputs (`staff_id`), pickup history and booking. `employee_id` (1001) is the caller-facing lookup key for verification. Translate using the verified staff record; do not interchange the two.
- **Acuity:** the current field is `acuity_level`; it represents caregiver capability, not resident acuity. Lower capability is currently a skill penalty, explicitly noted in reasons; a rename to `max_acuity` or a hard eligibility rule needs a coordinated schema/business decision.
- **Pay and declines:** `hourly_rate` is not used in ranking. Overtime is based on projected hours. Recent accepted pickups affect fairness. Cross-call decline-frequency policy is Week 2 and should reuse the existing offer history in the dispatch service; do not write duplicate counters.

## Function contract
`rank_candidates(shift, staff, now)` is the contract. Optional keyword-only extras supply the week's `schedule`, recent `pickups`, a `cfg` override (default `config/ranking.yaml`) and the `anchor` day. Without a schedule, rest, overlap and hours checks see an empty week. This minimal signature is retained for compatibility and tests only; live dispatch must supply the complete current schedule, anchor, config and pickup history, as `ShiftService._new_calloff()` currently does. The proposed shared wire contract is under Ethan’s PR #10; the ranking function is internal, not a duplicate Retell endpoint.
