# ShiftSaver Voice — PR #11: Day 2 Ranking Engine

**Author:** Vaishvi Patel — Ranking Engine Developer  
**Date:** December 29, 2026  
**Pull request:** [#11 — Day 2: ranking validation, test fixtures and documentation](https://github.com/vaishvi-patel-hub/shiftsaver-voice/pull/11)  
**Branch:** `feat/day2-ranking-validation` → `main`  
**Validated commit:** `46ce60ba410c4d945591cb4cf604be83da13dfe0`

## 1. Purpose

This pull request makes the existing caregiver ranking engine easier to test, understand and integrate with the rest of ShiftSaver Voice. It restores the missing automated test setup, adds ranking tests, improves human-readable explanations, and documents the data assumptions.

The ranking algorithm, scoring weights, eligibility thresholds and function signatures have not been changed.

## 2. Files changed

| File | Change | Why it matters |
| --- | --- | --- |
| [`app/ranking.py`](https://github.com/vaishvi-patel-hub/shiftsaver-voice/blob/46ce60ba410c4d945591cb4cf604be83da13dfe0/app/ranking.py) | Added a lower-acuity skill penalty explanation; made rest exclusion messages precise; clarified scheduled hours and overtime comments. | Supervisors can understand the ranking and exclusions without changing candidate order. |
| [`tests/conftest.py`](https://github.com/vaishvi-patel-hub/shiftsaver-voice/blob/46ce60ba410c4d945591cb4cf604be83da13dfe0/tests/conftest.py) | Restored shared pytest fixtures with synthetic data, isolated temporary state, a fixed test clock, fake dialer and simulated SMS. | Restores test collection and lets the team run tests without contacting caregivers or affecting runtime data. |
| [`tests/test_ranking.py`](https://github.com/vaishvi-patel-hub/shiftsaver-voice/blob/46ce60ba410c4d945591cb4cf604be83da13dfe0/tests/test_ranking.py) | Preserved existing tests and added nine ranking checks. | Detects regressions in minimum rest, fatigue, hourly-pay independence and readable acuity explanations. |
| [`docs/DATA_AND_RANKING_NOTES.md`](https://github.com/vaishvi-patel-hub/shiftsaver-voice/blob/46ce60ba410c4d945591cb4cf604be83da13dfe0/docs/DATA_AND_RANKING_NOTES.md) | Clarified scheduled rest, rolling weekly hours, caregiver IDs, acuity, overtime and future decline tracking. | Addresses Mr. Kashyap's feedback and helps prevent disagreement between data, ranking and integration components. |

## 3. Ranking rules and decisions

The existing engine filters ineligible caregivers before ranking eligible candidates. It considers employee status, original caller exclusion, role, certifications, availability, overlap, rest and weekly-hour limits. The weighted score considers skill, fatigue, overtime and fairness.

The current demo rest policy is:

| Scheduled rest gap | Treatment |
| --- | --- |
| Below 8 hours | Excluded |
| 8 to under 12 hours | Eligible under the rest check, with a fatigue penalty |
| 12 hours or more | No rest-gap penalty; other fatigue factors may still apply |

Rest before and after the replacement shift is checked. Other eligibility constraints continue to apply in every case. This PR tests the current behavior; it does not establish a new policy. Final agreement with the team is still required.

- Rest and working-hour calculations use scheduled shifts, not actual clock-in/out records.
- Internal staff IDs identify caregivers in ranking and dispatch; employee IDs support caller-facing identification.
- Hourly pay does not directly prioritize the cheapest caregiver.
- Declined-offer history and the proposed acuity schema rename are future coordinated changes, not implemented here.

## 4. Test results

The local suite was executed on the PR's four-file change set against baseline main commit `b465d178`.

| Test group | Passed |
| --- | ---: |
| Data validation | 13 |
| Flow | 10 |
| Hardening | 14 |
| Latency | 2 |
| Ranking | 33 |
| Resilience | 6 |
| Security | 11 |
| Verification | 9 |
| **Total** | **98** |

**Result:** 98 passed, 0 failed, 0 skipped, 2 dependency deprecation warnings; 3.30 seconds. Restoring fixtures alone allowed all 89 original tests to pass. The additional nine cases bring the total to 98.

### Three local ranking scenarios

| Shift | Eligible | Excluded | Interpretation |
| --- | ---: | ---: | --- |
| SH040 — Memory Care | 7 | 7 | Expected order verified in existing tests. |
| SH041 — Assisted Living | 8 | 6 | Existing scenario assertions passed; team answer key still needs confirmation. |
| SH042 — Skilled Nursing | 0 | 14 | Empty candidate list handled with exclusion reasons. |

Local performance sample: 200 synthetic candidates, an empty schedule, 10 runs; median 10.232 ms, maximum 12.151 ms. This is ranking computation time, **not live call latency**.

The simulated verified call-off, ranking, offer and booking workflow passed. An unverified call-off was refused in local testing. This is not a live Retell, SMS or dashboard demonstration.

## 5. How to reproduce

From the repository root, using a Python virtual environment and a clean checkout:

```bash
git fetch origin
git switch --track origin/feat/day2-ranking-validation
python -m pip install -r requirements.txt
python -m pytest tests/test_ranking.py -v
python -m pytest -q
```

If the feature branch already exists locally, use `git switch feat/day2-ranking-validation` instead. The tests use isolated mock data and do not require live Retell calls. Do not place real calls or expose credentials while testing.

## 6. Review and next steps

All four teammates were requested to review PR #11.

| Reviewer | Review status as checked December 29, 2026 |
| --- | --- |
| Ethan — Telephony | Approved |
| Kimberlin — Data and Schedule | Pending |
| Priya — Conversation and Verification | Pending |
| Saishree — Dashboard and Demo | Pending |

- [x] Restore missing fixtures and preserve existing tests.
- [x] Add ranking boundary tests and improve readable explanations.
- [x] Document current ranking assumptions.
- [x] Run the full local suite.
- [ ] Obtain remaining team reviews and satisfy repository merge requirements.
- [ ] Confirm minimum-rest policy and the three agreed scenario answer keys.
- [ ] Finalize the shared function contract and verify cross-component compatibility.
- [ ] Re-run tests after teammate changes merge.
- [ ] Collect Thursday's live call recordings, ranked list with reasons and dashboard timing evidence.

PR #11 is open and has not been merged. No production policy, shared Retell agent, hosting configuration, dashboard or caregiver roster was changed in this PR.

## 7. Summary

The main issue fixed was the missing shared test setup. The ranking engine's existing behavior is better tested and more explainable, with 98 automated tests passing locally. Shared policy approval and live end-to-end integration are still required before calling the full system ready for demonstration.
