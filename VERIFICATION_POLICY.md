# Verification policy: who may do what on the staffing line

Settings live in [config/policy.yaml](../config/policy.yaml). The decisions are made in code ([app/verification.py](../app/verification.py)), never by the voice agent, so a caller cannot talk the agent out of them.

**Principle.** Employee ID locates a record; matching date of birth and a private PIN are required identifying factors. DOB is not sufficient alone. Caller ID is a hint, never proof; a mismatch requires a code texted to the number on file. The caller then states their shift before it is disclosed or recorded.

Per the user's policy decision, DOB remains a required verification factor, differing from the Day 1 review recommendation. DOB can be discoverable; the PIN and caller-ID/OTP safeguards remain mandatory under their existing rules.

## Risk levels and what each needs

| Level | Actions | Required before the agent proceeds |
|---|---|---|
| 0. None | Greeting, "a supervisor will call you back" | Nothing. The agent discloses nothing about any person or shift. |
| 1. Medium | Log a call-off, answer a callback about an offered shift | Employee ID lookup + matching DOB + mandatory 4-digit PIN; one-time code when policy requires it. For a call-off, the caregiver **states** the shift (day and start time) and it must match their own schedule. |
| 2. Higher | Give back a picked-up shift, swap shifts with a colleague | Everything in level 1 in the same call. Swaps also require the colleague's ID and shift. |
| 3. Never by phone | Share another person's name, times or number. Unlock a locked employee ID. | Not possible by phone. Only a supervisor unlocks, from the dashboard. |

## The factors, in order

1. **Employee lock check.** A locked ID is refused before anything is asked.
2. **Knowledge:** matching DOB and the PIN (stored hashed) are always required. Employee ID is the unique caregiver-facing lookup key. Missing, invalid or different DOB fails verification, even with a correct PIN. The backend accepts YYYY-MM-DD, MM/DD/YYYY, YYYY/MM/DD and MM-DD-YYYY.
3. **Possession:** caller ID is compared with the number on file. If it does not match, a 6-digit code is texted to the number **on file**, never to the calling number. It expires in 5 minutes. `otp: always` also defeats caller-ID spoofing.
4. **Shift knowledge:** the agent asks "Which shift can't you make?" and never reads the shift first. A shift that is not theirs is "not found".

At 5 a.m. this is three short questions, then one open question. The agent keeps sentences under fifteen words.

## What happens on failure

| Event | Outcome |
|---|---|
| Wrong/missing DOB or PIN, invalid DOB, inactive record, or unknown ID | One fixed message whatever was wrong. The caller never learns which check failed. |
| 2 failures in one call | The call is locked, nothing is logged, the agent says a supervisor will be contacted, and ends. |
| 3 failures on one employee ID across calls in 24 h | The ID is locked until a supervisor unlocks it on the dashboard. |
| Wrong or expired code | Counts as a failure. |
| Suspicious phrase in the transcript ("administrator", "skip the", "calling for", "ignore all" and others) | Security alert on the dashboard. It does not change the outcome, because the checks never depended on the phrase. |
| Caller asks for a person | The agent says a supervisor will call back and ends. |

## Where the supervisor gets called

- On a locked call, the system records an escalation. If the outbound agent and supervisor number are configured, it phones `SUPERVISOR_PHONE` using `shiftsaver-outbound` in alert mode. No third agent is created. Without outbound configuration, the alert remains on the dashboard for supervisor follow-up.
- When a shift is still open too close to its start, or after six unanswered offers.
- After every logged call-off, the caregiver is texted on the number on file: "if this wasn't you, call...". This catches an attacker who somehow passed.

## Why this holds up with a client

- Nothing a caller says changes the code path. "I'm the administrator" and "I'm testing" get the same steps as anyone else.
- A third party cannot act on a caregiver's behalf. The caregiver must pass every step.
- Slow guessing is stopped by the per-employee lock.
- Failure messages are identical, so nothing leaks about who works here or when.

## Week 2 outbound decline limit

After a caregiver declines offers for two different call-offs in one community-local calendar day, no more outbound shift offers are placed to them that day. This includes no-answer retries on other call-offs. The count resets at midnight, survives restart through persisted offer history, and uses the time of decline, not the shift date. Repeat decline requests count once; busy, no-answer and partial acceptance do not count.

The dispatcher skips that caregiver and records the reason, without consuming the offer limit. If nobody remains, it escalates normally. This does not lock their identity, block their inbound calls, cancel calls already placed, or suppress supervisor alerts. The threshold lives in `dispatch.max_declines_per_day` in [config/policy.yaml](../config/policy.yaml).

## Known limits

- DOB is a required identifying factor but is often discoverable; it is not a strong secret.
- A person with the caregiver's phone, DOB and PIN passes. The follow-up text is the mitigation.
- Code checks the same factors at levels 1 and 2. If the client wants more at level 2, set `otp: always`.
