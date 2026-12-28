# Implementation Plan: Caretaker Record Dashboard

**Branch**: `003-caretaker-record-ui` | **Date**: 2026-12-27 | **Spec**: [spec.md](./spec.md)

## Summary

Build a read-only Streamlit dashboard for staffing coordinators to inspect persisted CoverageCase and confirmed CallOff records. Extend the existing FastAPI service with service-key-authenticated read endpoints that query the existing SQLite database and return privacy-filtered projections. Streamlit calls those endpoints server-side using the existing service API key; it does not connect to SQLite, expose the key to the browser, or present a built-in login screen. Display opaque staff IDs only. Restrict dashboard reachability to a trusted local/private network, VPN, or explicitly allowlisted source IP.

## Technical Context

**Language/Version**: Python 3.12.

**Primary Dependencies**: Existing FastAPI, Pydantic, Uvicorn, and standard-library `sqlite3`; add Streamlit and promote the existing `httpx` development dependency to a runtime dependency for dashboard-to-API requests. Pytest and FastAPI's test client remain the API test tools; Streamlit's app-testing support can exercise dashboard rendering.

**Storage**: Existing persistent SQLite database and existing `coverage_cases`, `call_offs`, `employees`, `shifts`, and `audit_events` tables. Do not create a second database or duplicate the shared Employee identity. The current schema uses `staff_id`; dashboard projections that call this `caretaker_id` map to the same stable identity.

**Testing**: Pytest unit, SQLite integration, API contract, dashboard component, and end-to-end tests using synthetic rows. No live calls or production employee data.

**Target Platform**: Python service on Linux (including the existing Ubuntu EC2 deployment) and operator browser. Run the Streamlit server on loopback or a private interface; allow remote access only through a trusted private network/VPN or explicitly allowlisted source IP.

**Project Type**: Existing single Python web-service project with a Streamlit dashboard component.

**Performance Goals**: No numerical latency or throughput target is specified. Case and CallOff reads must complete from the existing SQLite database without loading unrelated employee data; establish performance targets only after representative demo data is measured.

**Constraints**:

- SQLite remains the source of truth; the dashboard must use FastAPI and must never access the SQLite file directly.
- Only GET operations are added for dashboard data. Existing service API key permissions remain read-only; administrator writes are not part of this feature.
- The service API key is held by the Streamlit server in its environment and is never sent to browser code, rendered in the UI, or logged.
- Do not return or display `source_event_key`, `idempotency_key`, raw `escalation_reason`, employee phone numbers, transcripts, credentials, or unrelated employee data.
- A CoverageCase is not a confirmed absence unless its unique related CallOff exists.
- Store timestamps as UTC instants and render them using the configured Carecenter timezone.
- Case date filters use `opened_at`.
- Display opaque `staff_id` and `shift_id` references only; do not display employee names or employee codes.
- No built-in dashboard login is provided. A trusted private network/VPN or source-IP allowlist is mandatory before remote access.
- Use synthetic data until data use is authorized. Do not invent timezone, retention, or staffing-policy values.

**Scale/Scope**: One configured Carecenter and the shared SQLite-backed API. The dashboard reads cases and call-offs, filters cases by state and time, shows related record details, and reports refresh/error state. No record mutations, telephony controls, eligibility decisions, or shift booking.

## Constitution Check

- **Voice-first interaction — Pass**: The dashboard is supervisor-facing and does not replace employee phone workflows or add an employee-facing app/chat workflow.
- **Deterministic decisions — Pass**: The dashboard displays persisted backend state only. It does not decide eligibility, certification validity, ranking, or booking.
- **Idempotent and transactional integrity — Pass**: This feature creates no call-offs or bookings. It reads the unique source-event and call-off relationships and does not synthesize missing records.
- **Human escalation and auditability — Pass with implementation check**: Escalation states are surfaced without exposing raw free-form reason text. API reads use the existing audit mechanism, and error states do not imply resolution.
- **Maintainable architecture — Pass**: FastAPI owns authorized projections and SQLite access; SQLite remains persistence; Streamlit renders the operations dashboard. Streamlit does not bypass the API.
- **Privacy and security — Pass with deployment gate**: The dashboard contains no login form, but access is restricted to the approved private network/VPN or source-IP allowlist. The service key remains server-side; dashboard projections omit prohibited sensitive fields and employee names.
- **Test-driven reliability — Pass**: Add focused tests for case/CallOff relationships, incomplete records, projection redaction, API authorization, filtering, timezone rendering, refresh failures, and dashboard visibility.

**Pre-implementation gates**: Confirm the deployed dashboard is reachable only from its approved private network/VPN or allowlisted source IP. Configure `CARETAKER_SERVICE_API_KEY` on the Streamlit host using protected environment configuration. Use the existing configured Carecenter timezone. Do not enable production data until data authorization and applicable retention/security decisions are approved.

## Phase 0: Research

See [research.md](./research.md) for the architecture and security decisions, existing API integration findings, and open deployment assumptions.

## Phase 1: Design

- [Data model](./data-model.md): defines dashboard projections over existing SQLite entities without creating duplicate persistence models.
- [API contract](./contracts/dashboard-api.openapi.json): defines the read-only FastAPI endpoints consumed by the dashboard.
- [Quickstart](./quickstart.md): documents local synthetic-data configuration and the restricted-access deployment shape.

## Project Structure

### Documentation (this feature)

```text
specs/003-caretaker-record-ui/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── dashboard-api.openapi.json
└── checklists/
    └── requirements.md
```

### Source Code (project root)

```text
src/shiftsaver_voice_api/
├── api/
│   ├── caretakers.py                 # Existing caretaker CRUD routes
│   └── coverage.py                   # Read-only case and CallOff routes
├── schemas/
│   ├── caretaker.py                  # Existing caretaker schemas
│   └── coverage.py                   # Privacy-filtered dashboard projections
├── services/
│   ├── caretakers.py                 # Existing caretaker operations
│   └── coverage.py                   # Read and audit orchestration
├── repositories/
│   ├── caretakers.py                 # Existing caretaker queries/writes
│   └── coverage.py                   # SQLite case and CallOff reads
├── dashboard/
│   ├── app.py                        # Streamlit UI; no login screen
│   ├── api_client.py                 # Server-side HTTP client for FastAPI
│   └── views/
│       ├── cases.py                  # CoverageCase list, filters, and refresh state
│       ├── call_offs.py              # Confirmed CallOff view
│       └── case_detail.py            # Selected case and optional CallOff details
├── database/
│   ├── connection.py                 # Existing SQLite connection/transactions
│   └── migrations/                   # Existing shared schema; extend only if required
└── main.py                           # Existing FastAPI application

tests/
├── unit/
│   ├── test_coverage_projections.py
│   ├── test_dashboard_api_client.py
│   ├── test_dashboard_configuration.py
│   ├── test_dashboard_cases_view.py
│   ├── test_dashboard_call_offs_view.py
│   └── test_dashboard_case_detail_view.py
├── integration/
│   └── test_coverage_dashboard_queries.py
├── contract/
│   └── test_coverage_dashboard_api.py
└── e2e/
    └── test_coverage_dashboard.py
```

**Structure Decision**: Extend the existing FastAPI package and SQLite database rather than introducing a separate service or data store. Keep Streamlit under the same Python project, with a small server-side API client. The UI consumes only the documented API contract, which keeps database access, authorization, projection filtering, and audit behavior in the backend.

## Complexity Tracking

No constitution violations or additional architectural projects are proposed.
