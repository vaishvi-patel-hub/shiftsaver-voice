# ShiftSaver Voice — Executive Slides

**Audience:** Executive and operations stakeholders  
**Prepared:** 28 December 2026  
**Target demo:** 15 January 2027  
**Status:** Proposed solution and prototype plan; operational policies and deployment access controls require approval.

---

## Slide 1 — ShiftSaver Voice

### Phone-first staff call-off and shift coverage

- Automate the response to an unexpected staff absence.
- Help qualified staff hear about open shifts by ordinary phone call.
- Give supervisors clear visibility and a reliable escalation path.

**Executive objective:** Reduce manual coordination while protecting staffing-rule compliance and resident-care continuity.

---

## Slide 2 — Overview

- A caregiver calls to report that they cannot work a scheduled shift.
- The system verifies the caller, confirms the shift, and records the call-off.
- Deterministic backend rules identify and rank eligible replacements.
- Voice outreach proceeds one candidate at a time; booking is confirmed by the backend.
- A supervisor is escalated when verification fails, coverage is not secured, or a critical issue occurs.

**Primary users:** Care staff, replacement staff, supervisors/staffing coordinators, and system administrators.

---

## Slide 3 — Problem

- Call-offs can arrive overnight, on weekends, or close to shift start.
- Supervisors may need to verify details, check qualifications and schedules, and contact multiple staff manually.
- Delays and fragmented records make it harder to know whether coverage is confirmed.
- A replacement who lacks required qualifications, overlaps another shift, has insufficient rest, or exceeds approved hour limits must not be offered the shift.

**Impact to address:** Administrative workload, time to coverage, unfilled shifts, avoidable overtime, and continuity of resident care. Baselines and improvement targets still need stakeholder agreement.

---

## Slide 4 — Personas

| Persona | Need |
|---|---|
| **Caregiver / care staff** | Report a call-off in natural speech and confirm the correct shift without an app or portal. |
| **Available replacement staff** | Hear a concise shift offer and explicitly accept or decline by phone. |
| **Supervisor / staffing coordinator** | See case status and confirmed absences; take over unresolved or urgent cases. |
| **Administrator** | Maintain staff, roles, qualifications, approved staffing policies, and access configuration. |

The MVP is operationally focused; it is not a resident-facing or clinical decision system.

---

## Slide 5 — Solution and guardrails

- **Voice-first:** ordinary inbound and outbound phone calls; no employee app, chat, or keypad-dependent flow.
- **Deterministic decisions:** Python/FastAPI verifies identity, checks qualifications and staffing rules, ranks candidates, and books shifts.
- **Safe offers:** no candidate is offered a shift until all configured hard eligibility checks pass.
- **Reliable booking:** idempotency, transactional operations, and final eligibility revalidation prevent duplicate or conflicting assignments.
- **Human escalation:** supervisors handle unresolved shortages, failed verification, and critical errors.
- **Auditable and private:** record outcomes and decisions; limit employee data to authorized services and approved retention.

**Boundary:** The language model supports conversation; it does not independently decide eligibility or confirm a booking.

---

## Slide 6 — Business flow

1. Staff member calls and reports a call-off.
2. Agent verifies identity before revealing schedule information.
3. Backend retrieves the scheduled shift; agent reads it back and obtains confirmation.
4. Backend records one call-off and an audit event.
5. Backend filters candidates against role, qualifications/certifications, availability, conflicts, rest, and approved hour limits.
6. Voice agent calls eligible candidates sequentially and records accept, decline, voicemail, no-answer, or failure.
7. On acceptance, backend revalidates and atomically books the shift; outreach stops after confirmed booking.
8. If no eligible acceptance is secured by the approved cutoff, notify the authorized supervisor.

**Policy inputs still requiring stakeholder configuration:** verification factors, certification rules, rest/overtime limits, contact windows, retry limits, deadlines, and escalation contacts.

---

## Slide 7 — Technology used

| Technology | Responsibility | Status |
|---|---|---|
| **Retell AI + phone network** | Voice interaction, speech recognition/synthesis, calls, and event delivery | Target integration; not part of the current caretaker/dashboard prototype |
| **Python 3.12 + FastAPI + Pydantic** | Authenticated API, validation, deterministic business rules, and audit orchestration | Current API foundation; full eligibility and booking workflows remain planned |
| **SQLite** | Persistent staff, shift, case, call-off, and audit records | Current source of truth |
| **Streamlit** | Read-only operations dashboard for cases and confirmed call-offs | Implemented; uses the API, not direct database access |
| **httpx / Uvicorn / pytest / uv** | Server-side API client, local ASGI serving, tests, and dependency management | Current development stack |

**Current prototype:** caretaker-record API, SQLite persistence, read-only dashboard, and opt-in synthetic dashboard data. Do not present this as a completed live voice coverage deployment.

---

## Slide 8 — Architecture

```mermaid
flowchart LR
    Staff[Care staff phones] <--> Carrier[Phone network]
    Carrier <--> Retell[Retell AI voice layer]
    Retell -->|authenticated webhooks / tool requests| API[Python / FastAPI]
    API --> Rules[Deterministic verification, eligibility, ranking, booking]
    Rules <--> DB[(SQLite source of truth)]
    Supervisor[Supervisor browser] --> UI[Streamlit operations dashboard]
    UI -->|read-only API calls| API
    API --> Audit[Audit events]
    Rules -->|exception / no coverage| Human[Authorized supervisor]
```

- Retell handles voice; backend code owns business decisions and state changes.
- Streamlit is a read-only API client; it never opens the SQLite database.
- Workforce-system write-back is out of MVP scope unless explicitly approved.

---

## Slide 9 — Deployment

```mermaid
flowchart TB
    subgraph External[External services and users]
        Phones[Employee phones]
        Retell[Retell AI / telephony]
        Browser[Supervisor browser]
    end

    subgraph Trusted[Ubuntu application host / trusted network]
        Edge[Nginx with TLS and VPN/private-network or source-IP restriction]
        UI[Streamlit on loopback or private interface]
        API[FastAPI on loopback]
        DB[(SQLite file with least-privilege filesystem access)]
    end

    Phones <--> Retell
    Retell <-->|approved secure integration| API
    Browser --> Edge
    Edge --> UI
    UI -->|server-side API key; read-only| API
    API --> DB
```

- Keep API and dashboard listeners private; do not expose ports 8000 or 8501 directly to the public internet.
- The dashboard has **no login screen**. Remote reachability must be limited by a private network/VPN or an explicit source-IP allowlist.
- Store keys outside source control; use HTTPS for non-loopback API traffic and protect the SQLite file.
- **Deployment gate:** actual EC2 Nginx, security-group, and access-boundary configuration still requires verification before remote use.

---

## Slide 10 — Project plan

**Proposed delivery window: 28 December 2026 – 15 January 2027**

| Dates | Focus | Exit evidence |
|---|---|---|
| **28–30 Dec** | Confirm scope, personas, risks, demo scenario, and policy owners | Approved demo scope; unresolved thresholds recorded rather than guessed |
| **31 Dec–4 Jan** | Finalize API/data contracts, voice prompts, synthetic data, and test plan | Reviewed workflow and test cases |
| **5–8 Jan** | Build backend workflow slices and voice/webhook integration in a sandbox | Eligibility and failure-path tests; integration status made explicit |
| **11–13 Jan** | Integrate case tracking, sequential outreach, booking, audit, and dashboard | End-to-end synthetic scenario passes or gaps are documented |
| **14 Jan** | Rehearse, validate privacy/access controls, prepare fallback walkthrough | Demo checklist and safe fallback confirmed |
| **15 Jan** | Executive demo and decisions | Stakeholder feedback, next-phase scope, and policy owners |

**Schedule assumption:** This is a proposed plan, not a commitment that all telephony, workforce-system, or production integrations will be complete. Demonstrate live sandbox voice only if access and approvals are ready; otherwise use a clearly labeled simulation.

---

## Slide 11 — Demo

### Planned 15 January walkthrough

1. Show an inbound call-off scenario and the identity/shift-confirmation checkpoints (live sandbox or labeled simulation).
2. Show backend eligibility checks and why an ineligible synthetic candidate is excluded.
3. Demonstrate sequential offer outcomes and a successful, revalidated booking—or the supervisor escalation path.
4. Open the dashboard and review coverage states, a confirmed call-off, case detail, and escalation indicator.
5. Show audit evidence and explain what data is intentionally hidden.

### Available dashboard-only demo today

- Seeded local data covers all six case states and includes two confirmed call-offs.
- Run `scripts/seed_dashboard_demo.py --confirm-demo-data` against a local synthetic database, then start the API and Streamlit UI.
- The dashboard demo does **not** make live calls or demonstrate completed eligibility/booking automation.

**Demo safety:** Use synthetic records only. Do not show real employee contact details, schedules, transcripts, or credentials.
