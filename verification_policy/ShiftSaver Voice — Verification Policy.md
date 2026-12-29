# Verification policy: who may do what on the staffing line

Settings live in [config/policy.yaml](../config/policy.yaml). The decisions are made in code ([app/verification.py](../app/verification.py)), never by the voice agent, so a caller cannot talk the agent out of them.

**Principle.** Caller ID is a hint, never proof. A caller must prove who they are with things only the caregiver knows, and must then show they know their own schedule before anything is recorded or said.

## Risk levels and what each needs

| Level | Actions | Required before the agent proceeds |
|---|---|---|
| 0. None | Greeting, "a supervisor will call you back" | Nothing. The agent discloses nothing about any person or shift. |
| 1. Medium | Log a call-off, answer a callback about an offered shift | Employee ID + date of birth + 4-digit PIN, then the caregiver **states** the shift (day and start time) and it must match their own schedule. |
| 2. Higher | Give back a picked-up shift, swap shifts with a colleague | Everything in level 1 in the same call. Swaps also require the colleague's ID and shift. |
| 3. Never by phone | Share another person's name, times or number. Unlock a locked employee ID. | Not possible by phone. Only a supervisor unlocks, from the dashboard. |

## The factors, in order

1. **Employee lock check.** A locked ID is refused before anything is asked.
2. **Knowledge:** employee ID, date of birth, PIN. ID and date of birth can be found out, so the PIN (stored hashed) carries the weight.
3. **Possession:** caller ID is compared with the number on file. If it does not match, a 6-digit code is texted to the number **on file**, never to the calling number. It expires in 5 minutes. `otp: always` also defeats caller-ID spoofing.
4. **Shift knowledge:** the agent asks "Which shift can't you make?" and never reads the shift first. A shift that is not theirs is "not found".

At 5 a.m. this is three short questions, then one open question. The agent keeps sentences under fifteen words.

## What happens on failure

| Event | Outcome |
|---|---|
| Wrong detail, or unknown ID | One fixed message whatever was wrong. The caller never learns which detail failed. |
| 2 failures in one call | The call is locked, nothing is logged, the agent says a supervisor will be contacted, and ends. |
| 3 failures on one employee ID across calls in 24 h | The ID is locked until a supervisor unlocks it on the dashboard. |
| Wrong or expired code | Counts as a failure. |
| Suspicious phrase in the transcript ("administrator", "skip the", "calling for", "ignore all" and others) | Security alert on the dashboard. It does not change the outcome, because the checks never depended on the phrase. |
| Caller asks for a person | The agent says a supervisor will call back and ends. |

## Where the supervisor gets called

- On a locked call, the system records an escalation and phones the supervisor number (`SUPERVISOR_PHONE`).
- When a shift is still open too close to its start, or after six unanswered offers.
- After every logged call-off, the caregiver is texted on the number on file: "if this wasn't you, call...". This catches an attacker who somehow passed.

## Why this holds up with a client

- Nothing a caller says changes the code path. "I'm the administrator" and "I'm testing" get the same steps as anyone else.
- A third party cannot act on a caregiver's behalf. The caregiver must pass every step.
- Slow guessing is stopped by the per-employee lock.
- Failure messages are identical, so nothing leaks about who works here or when.

## Known limits

- The PIN is the only secret that a family member or colleague would not know. A shared PIN defeats it.
- A person with the caregiver's phone, PIN and date of birth passes. The follow-up text is the mitigation.
- Code checks the same factors at levels 1 and 2. If the client wants more at level 2, set `otp: always`.
