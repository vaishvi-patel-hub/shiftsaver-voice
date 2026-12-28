# Data, awkward cases, ranking scenarios and weights

Test scenario: "today" is day 0, the call-off is S001 Maria Lopez's Memory Care shift tomorrow 07:00-15:00 (CNA, needs Dementia Care), clock 05:00.

## Awkward cases and expected outcome

| # | Case | Person | Expected |
|---|------|--------|----------|
| 1 | Clocked out 23:00, "available" at 07:00 | S002 James | Eligible (8h rest is legal) but ranked below rested colleagues |
| 2 | Already at 40h, this shift would be overtime | S003 Aisha | Eligible; overtime score drops below every no-OT option; reason says "OT" |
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
- Overtime: a cost, and any OT drops a person below every no-OT option.
- Fairness is lowest as a score weight so it cannot override safety, but it is also the tiebreaker, so the same three people do not always win.

## Three ranking scenarios (pinned in `tests/test_ranking.py`)
Clock: Thursday-equivalent "today" 05:00 ET.

1. **Memory Care call-off (SH040, CNA, Dementia Care).** Order: S013, S014, S009, S011, S002, S003, S010.
   - The Haddad twins lead: certified, knows the unit, rested 40h, 16 of 48h, no recent pickups.
   - S009 Emily is just as qualified but is third because of 3 extra shifts in 14 days (fairness).
   - S011 is rested but less experienced on the unit. S002 is legal but only 8h rested and on a 4th day in a row.
   - S003 would be in overtime, so she sits below every no-OT option. S010 is new to Memory Care and last.
   - Excluded: S001 (the caller), S004 (64h > 60h cap), S005 (LPN), S006 (no certification), S007 (working elsewhere), S008 (time off), S012 (inactive).
2. **Assisted Living call-off (SH041, CNA, acuity 1).** Order starts S010, S006, then the twins.
   - The two people who know Assisted Living and are rested come first. Kevin has only 8 of 40h, so fairness helps him too.
   - S003 knows the unit but still sits below the rested twins because of overtime. She does rank above tired S002.
   - Shows skill fit mattering more on the unit that fits, not just on Memory Care.
3. **Skilled Nursing LPN call-off (SH042).** Nobody is eligible: the only other LPN is the caller. The result is an empty list with a reason for each of the 14 exclusions, so the supervisor sees why and can escalate.

## Function contract
`rank_candidates(shift, staff, now)` is the contract. Optional keyword-only extras supply the week's `schedule`, recent `pickups`, a `cfg` override (default `config/ranking.yaml`) and the `anchor` day. Without a schedule, rest, overlap and hours checks see an empty week.
