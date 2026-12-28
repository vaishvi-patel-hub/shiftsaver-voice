# Tasks: Caretaker Record Dashboard

**Input**: Design documents from `specs/003-caretaker-record-ui/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/dashboard-api.openapi.json`

**Tests**: Required by the project constitution and feature success criteria. Write focused tests before implementation and verify they fail for the missing behavior.

## Phase 1: Setup

**Purpose**: Add dashboard dependencies and create the planned module/test layout.

- [x] T001 [P] Add Streamlit and promote `httpx` from development-only to a runtime dependency in `pyproject.toml`; update `uv.lock` and confirm Python 3.12 compatibility.
- [x] T002 [P] Create dashboard view modules under `src/shiftsaver_voice_api/dashboard/` and focused test files under `tests/{unit,integration,contract,e2e}/` as defined in `plan.md`.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Provide a server-side API client, configuration, and shared projection schemas used by all dashboard stories.

- [x] T003 [P] Write dashboard API-client unit tests in `tests/unit/test_dashboard_api_client.py` for service-key header handling, timeouts, authentication failures, backend failures, malformed responses, and ensuring secrets are not included in errors or logs.
- [x] T004 [P] Write projection schema tests in `tests/unit/test_coverage_projections.py` proving `source_event_key`, `provider_call_id`, `idempotency_key`, raw `escalation_reason`, employee names/codes, phone numbers, transcripts, and unknown fields cannot appear in dashboard responses.
- [x] T005 Implement server-side dashboard configuration and an `httpx` client in `src/shiftsaver_voice_api/dashboard/api_client.py`; read API base URL and service key from environment, send the key only to FastAPI, and surface explicit unavailable/error results without stale-data success fallbacks.
- [x] T006 Implement privacy-filtered Pydantic response schemas in `src/shiftsaver_voice_api/schemas/coverage.py` for CoverageCase summaries, CallOff summaries, and case detail with an optional persisted CallOff.
- [x] T007 [P] Write dashboard configuration tests in `tests/unit/test_dashboard_configuration.py` proving missing API base URL or service key fails clearly and never falls back to public or unauthenticated access.

**Checkpoint**: Dashboard client, shared schemas, and service-key authorization behavior are ready; the dashboard has no login form and does not access SQLite.

---

## Phase 3: User Story 1 - Review Coverage Cases (Priority: P1)

**Goal**: Show all persisted CoverageCases with state, timestamps, state/time filters, refresh status, and a distinct indication of whether a CallOff exists.

**Independent Test**: Seed cases in every supported state, with and without CallOff records; verify each case appears once, filters return expected cases, and cases without a CallOff are not marked as confirmed absences.

### Tests for User Story 1

- [x] T008 [P] [US1] Write GET contract tests in `tests/contract/test_coverage_dashboard_api.py` for `/coverage-cases`, service/admin authorization, state and time filters, response shape, invalid filters, and sensitive-field exclusion.
- [x] T009 [P] [US1] Write SQLite integration tests in `tests/integration/test_coverage_dashboard_queries.py` for complete case listing, optional CallOff detection, no duplicate rows, nullable staff/shift references, `opened_at` filter boundaries, and UTC timestamps.
- [x] T010 [P] [US1] Write Streamlit view tests in `tests/unit/test_dashboard_cases_view.py` for all case states, active filters/counts, timezone labels, refresh timestamp, no-CallOff labeling, and backend error state.

### Implementation for User Story 1

- [x] T011 [US1] Implement privacy-limited CoverageCase queries and optional CallOff existence lookup in `src/shiftsaver_voice_api/repositories/coverage.py`; select only projection fields and never select source keys, provider IDs, phone numbers, or raw escalation reasons.
- [x] T012 [US1] Implement case-list filtering, projection mapping, and read audit orchestration in `src/shiftsaver_voice_api/services/coverage.py`; derive `has_confirmed_call_off` only from a persisted CallOff and convert malformed stored data into an explicit safe error.
- [x] T013 [US1] Implement `GET /coverage-cases` in `src/shiftsaver_voice_api/api/coverage.py` using the existing service-or-administrator GET dependency and contract in `specs/003-caretaker-record-ui/contracts/dashboard-api.openapi.json`.
- [x] T014 [US1] Implement the case list, state/time filters, explicit refresh, last-successful-load time, and safe unavailable state in `src/shiftsaver_voice_api/dashboard/views/cases.py`.
- [x] T015 [US1] Integrate the cases view into `src/shiftsaver_voice_api/dashboard/app.py` without adding a login screen or exposing API credentials to rendered UI.

**Checkpoint**: US1 independently displays all persisted cases and never treats a case without a CallOff as a confirmed absence.

---

## Phase 4: User Story 2 - Review Confirmed Call-Offs (Priority: P1)

**Goal**: Show only persisted CallOff records and their linked case, employee, and shift references.

**Independent Test**: Seed cases with and without CallOffs; verify the confirmed-call-off view contains each persisted CallOff once and contains no fabricated absence.

### Tests for User Story 2

- [x] T016 [P] [US2] Add contract tests in `tests/contract/test_coverage_dashboard_api.py` for `GET /call-offs`, its filters, response fields, service/admin permissions, and exclusion of `idempotency_key` and unrelated employee information.
- [x] T017 [P] [US2] Add integration tests in `tests/integration/test_coverage_dashboard_queries.py` for CallOff-to-case uniqueness, employee/shift reference consistency, missing or inconsistent linked data, filtering, and confirmed timestamp handling.
- [x] T018 [P] [US2] Write confirmed-call-off view tests in `tests/unit/test_dashboard_call_offs_view.py` proving only API-returned CallOff records are rendered and controlled reason categories follow the display policy.

### Implementation for User Story 2

- [x] T019 [US2] Implement read-only CallOff queries in `src/shiftsaver_voice_api/repositories/coverage.py`, joined to the related CoverageCase and limited to the approved projection fields.
- [x] T020 [US2] Implement CallOff identity/relationship validation and safe response mapping in `src/shiftsaver_voice_api/services/coverage.py`; never infer a CallOff from case state or repair inconsistent stored references.
- [x] T021 [US2] Implement `GET /call-offs` in `src/shiftsaver_voice_api/api/coverage.py` using the existing GET authorization dependency and documented contract.
- [x] T022 [US2] Implement the separate confirmed-call-off view in `src/shiftsaver_voice_api/dashboard/views/call_offs.py` and connect it to the shared Streamlit app.

**Checkpoint**: US2 independently lists confirmed absences from persisted CallOff records only.

---

## Phase 5: User Story 3 - Inspect a Case Safely (Priority: P2)

**Goal**: Show selected CoverageCase details and an optional CallOff without exposing raw sensitive fields or inferring nullable references.

**Independent Test**: Open synthetic cases with and without CallOffs, nullable references, and escalation states; verify details match persisted links and no prohibited fields are returned or rendered.

### Tests for User Story 3

- [x] T023 [P] [US3] Add contract tests in `tests/contract/test_coverage_dashboard_api.py` for `GET /coverage-cases/{case_id}`, not-found behavior, optional `call_off: null`, escalation indicator, and response redaction.
- [x] T024 [P] [US3] Add case-detail projection integration tests in `tests/integration/test_coverage_dashboard_queries.py` for left-join behavior, matching case/CallOff/staff/shift references, nullable fields, timestamps, and inconsistent linked data.
- [x] T025 [P] [US3] Write detail-view tests in `tests/unit/test_dashboard_case_detail_view.py` for escalation indicators without raw reasons, unavailable nullable references, optional CallOff display, and explicit load errors.

### Implementation for User Story 3

- [x] T026 [US3] Implement a single-case repository query in `src/shiftsaver_voice_api/repositories/coverage.py` that returns the case and at most its unique related CallOff.
- [x] T027 [US3] Implement case detail projection and safe not-found/inconsistent-data handling in `src/shiftsaver_voice_api/services/coverage.py`.
- [x] T028 [US3] Implement `GET /coverage-cases/{case_id}` in `src/shiftsaver_voice_api/api/coverage.py` and match the OpenAPI contract.
- [x] T029 [US3] Implement the selected-case detail view in `src/shiftsaver_voice_api/dashboard/views/case_detail.py` and connect case selection/navigation in `src/shiftsaver_voice_api/dashboard/app.py`.

**Checkpoint**: US3 displays persisted case detail and an optional persisted CallOff without inventing fields or exposing prohibited data.

---

## Phase 6: Polish and Cross-Cutting Validation

**Purpose**: Verify the full dashboard workflow, API contract, privacy guarantees, and deployment boundary.

- [x] T030 [P] Add end-to-end dashboard tests in `tests/e2e/test_coverage_dashboard.py` using a temporary SQLite database, FastAPI test app, synthetic cases, and Streamlit test tooling.
- [x] T031 [P] Add OpenAPI conformance checks in `tests/contract/test_coverage_dashboard_api.py` for all three documented GET routes, API-key requirements, response schemas, and error status codes in `specs/003-caretaker-record-ui/contracts/dashboard-api.openapi.json`.
- [x] T032 Verify via response, rendered-view, and log tests that API keys, employee names/codes, phone numbers, source-event keys, idempotency keys, raw escalation text, transcripts, and request bodies are not exposed.
- [ ] T033 Verify the deployed Streamlit listener and Nginx/security-group configuration restrict dashboard access to a private network/VPN or explicit source-IP allowlist; confirm no public unauthenticated route reaches the dashboard.
- [x] T034 Update `specs/003-caretaker-record-ui/quickstart.md` with final configuration and execute its local steps using synthetic data.
- [x] T035 Run the full Python test suite, validate the API contract, and verify SQLite remains the sole source of truth with no dashboard direct-file access.
- [x] T036 Add an explicit local-only synthetic-data seed command that populates all case states and persisted CallOff examples without adding dashboard write actions.

> T033 remains open until the actual EC2 Nginx and security-group boundary is
> inspected; a local repository test cannot verify the deployed network policy.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001 and T002 can run independently.
- **Foundational (Phase 2)**: Depends on Setup; T005 depends on the client and configuration tests in T003 and T007, and T006 depends on schema tests in T004. This phase blocks user-story implementation.
- **User Stories (Phases 3–5)**: Depend on the foundation. Implement stories in priority order to avoid concurrent changes to the shared API/service and Streamlit app files.
- **Polish (Phase 6)**: Depends on the desired stories being complete.

### User Story Dependencies

- **US1 (P1)**: Begins after the foundation and establishes the case list and shared dashboard shell.
- **US2 (P1)**: Begins after the foundation; shares API repository/service files and dashboard app integration with US1, so sequential implementation is preferred.
- **US3 (P2)**: Begins after the foundation; uses the case selection established by US1 and reuses the repository/service and dashboard app files. Implement after US1; it can be developed before US2 if the separate view modules are kept independent.

### Within Each User Story

- Write and run the focused contract, integration, and view tests before implementation; verify the tests fail for the missing behavior.
- Implement SQLite query/projection, then service behavior, then FastAPI route, then Streamlit view integration.
- Preserve existing `staff_id` identity and use only synthetic data.
- Keep each story independently testable before proceeding to the next.

---

## Implementation Strategy

### MVP First

1. Complete dependency and module setup.
2. Complete shared API client, response schemas, and service-key authorization checks.
3. Implement US1 case listing and independently validate the no-CallOff behavior.
4. Implement US2 confirmed CallOff list and validate that only persisted CallOff records appear.
5. Implement US3 selected-case details and safe handling of nullable/mismatched links.
6. Validate the full workflow and trusted deployment boundary before any non-synthetic use.

### Notes

- `[P]` marks work in separate files with no unmet prerequisites; do not parallelize tasks that edit the same shared source file.
- Tests are required by the project constitution even though the generic task template marks tests optional.
- Dashboard reads are API-only; no view or Streamlit code may open the SQLite database.
- The service API key remains server-side and must not be sent to browser-rendered code.
- The no-login-screen requirement is not authorization; do not expose the dashboard publicly without the approved private network/VPN or source-IP allowlist.
