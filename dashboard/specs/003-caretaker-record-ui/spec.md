# Feature Specification: Caretaker Record Dashboard

**Feature Branch**: `003-caretaker-record-ui`

**Created**: 2026-12-27

**Status**: Draft

**Input**: User description: "Create spec 003-caretaker-record-ui for creating dashboard using streamlit without login screen. Use data models coverage case and call off."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Review Coverage Cases (Priority: P1)

As a staffing coordinator, I want to see inbound call-off interactions and their current states in one operational dashboard, so I can identify which cases need attention.

**Why this priority**: Supervisors need to distinguish active coverage work and unresolved cases without treating every inbound interaction as a confirmed absence.

**Independent Test**: Load synthetic cases in each supported state, including cases with no CallOff, and verify that the dashboard lists them with accurate state and confirmed-absence indication.

**Acceptance Scenarios**:

1. **Given** persisted CoverageCases exist, **When** an authorized operator opens the dashboard, **Then** the dashboard lists each case once with its state and opened/updated timestamps.
2. **Given** a CoverageCase has no related CallOff, **When** it appears in the dashboard, **Then** it is labeled as an interaction without a confirmed absence and is not presented as a completed call-off.
3. **Given** the operator selects a supported case state or time filter, **When** the filter is applied, **Then** only matching cases are displayed and the total reflects the filtered results.
4. **Given** the data service is unavailable, **When** the dashboard attempts to load cases, **Then** it displays a clear error state and does not present stale data as current.

### User Story 2 - Review Confirmed Call-Offs (Priority: P1)

As a staffing coordinator, I want confirmed CallOff records shown separately from CoverageCases, so I can review only absences that completed employee verification, shift read-back, and explicit confirmation.

**Why this priority**: A case can stop before an absence is confirmed; keeping the records distinct prevents inaccurate staffing decisions.

**Independent Test**: Seed cases both with and without related CallOff records and verify that only the linked CallOff appears in the confirmed-absence view.

**Acceptance Scenarios**:

1. **Given** a CoverageCase has a related CallOff, **When** confirmed call-offs are displayed, **Then** the CallOff appears once with its confirmation time, case reference, original employee reference, and shift reference.
2. **Given** a CoverageCase has no related CallOff, **When** confirmed call-offs are displayed, **Then** no CallOff row is fabricated for that case.
3. **Given** a CallOff references a case, employee, or shift, **When** the operator opens its details, **Then** the dashboard shows only the linked case, employee, and shift context permitted for the operator.
4. **Given** duplicate source-event retries occur, **When** the dashboard reloads, **Then** it shows one case per source and source-event key and one confirmed absence per CallOff record.

### User Story 3 - Inspect a Case Safely (Priority: P2)

As an authorized supervisor, I want to inspect a selected case and its confirmed call-off context, so I can understand its progress without exposing unnecessary sensitive data.

**Why this priority**: A concise case view supports operational follow-up while limiting exposure of protected employee and call information.

**Independent Test**: Open synthetic cases with and without escalation and CallOff data; verify permitted fields are visible and prohibited raw sensitive fields are absent.

**Acceptance Scenarios**:

1. **Given** a case is in `needs_review` or `escalated`, **When** the operator opens it, **Then** the dashboard indicates that escalation is required without displaying the raw free-form escalation reason.
2. **Given** a case is linked to an employee or shift, **When** details are shown, **Then** identifiers and any approved display fields refer to the originally assigned employee and shift.
3. **Given** a case has no employee or shift reference because verification or confirmation is incomplete, **When** details are shown, **Then** the dashboard displays those references as unavailable and does not infer them.
4. **Given** the operator refreshes a case, **When** newer persisted state is available, **Then** the dashboard shows that state and its updated timestamp.

### Edge Cases

- A case has no related CallOff because the interaction stopped before verification and confirmation.
- A CallOff is missing for a case in an unexpected later state; the dashboard must show the persisted records as-is and must not invent an absence.
- A CallOff references a case, employee, or shift that cannot be resolved; the view must identify incomplete linked data without substituting another record.
- A case has nullable employee, shift, or provider call identifiers.
- Multiple cases share a display timestamp; stable case IDs must keep rows distinguishable.
- Timestamps are UTC in storage and must be displayed consistently with the configured Carecenter timezone.
- Required dashboard data cannot be retrieved or contains malformed values.
- A user attempts to access the dashboard from outside the configured trusted access boundary.
- A raw escalation reason, idempotency key, phone number, transcript, credential, or unrelated employee data is present in the backing store.

## Requirements *(mandatory)*

### Scope Boundaries

**In scope**:

- A Streamlit operational dashboard for reviewing CoverageCase and CallOff records.
- Separate views or clearly separate sections for all coverage interactions and confirmed call-offs.
- Case-state and time-based filtering, refresh, and selected-case details.
- Read-only access to the persisted coverage records through an authorized data interface.
- A dashboard with no built-in login screen.
- Synthetic data for development and demonstration.

**Out of scope**:

- Creating, editing, deleting, or manually resolving CoverageCase or CallOff records.
- Initiating calls, changing employee schedules, evaluating eligibility, ranking candidates, or booking shifts.
- Displaying raw call transcripts, employee phone numbers, idempotency keys, credentials, or raw free-form escalation reasons.
- Replacing backend API authorization, audit logging, or approved supervisor escalation procedures.
- Public unauthenticated access to employee or staffing data.

### Functional Requirements

- **FR-001**: The dashboard MUST be implemented using Streamlit and MUST NOT present a built-in username/password or sign-in screen.
- **FR-002**: The dashboard MUST be read-only for CoverageCase and CallOff data; it MUST NOT create, change, or delete these records.
- **FR-003**: The dashboard MUST retrieve data through an authorized backend interface and MUST NOT connect directly to or read the SQLite database file.
- **FR-004**: A deployment without an in-dashboard login MUST be reachable only from a trusted local/private network, VPN, or explicitly allowlisted source IP at the network or reverse-proxy boundary. The dashboard MUST NOT be publicly reachable without an authentication screen or other approved access control.
- **FR-005**: The dashboard MUST provide a coverage-case view that includes one row per CoverageCase and presents the case state and opened/updated times.
- **FR-006**: The dashboard MUST support filtering coverage cases by the defined state values and a user-selected range of `opened_at` timestamps; it MUST identify the active filters and matching result count.
- **FR-007**: The dashboard MUST provide a distinct confirmed-call-off view based on persisted CallOff records and their related CoverageCase records.
- **FR-008**: A CoverageCase without a related CallOff MUST NOT appear as a confirmed absence. The dashboard MUST clearly distinguish interaction/case state from confirmed CallOff state.
- **FR-009**: The dashboard MUST show nullable employee and shift references as unavailable when not yet assigned or confirmed and MUST NOT infer missing references.
- **FR-010**: The dashboard MUST show an escalation indicator for `needs_review` and `escalated` cases but MUST NOT return or display raw free-form `escalation_reason` text.
- **FR-011**: CallOff details MUST include only the confirmed CallOff identifier, related case, original employee and shift identifiers, optional controlled reason category, and confirmation timestamp. The dashboard MUST NOT expose the CallOff `idempotency_key` or employee names/codes.
- **FR-012**: The dashboard MUST NOT display or log employee phone numbers, credentials, raw transcripts, request bodies, idempotency keys, or unrelated employee records.
- **FR-013**: Timestamps MUST be treated as UTC instants in storage and displayed using the configured Carecenter timezone; the interface MUST identify the timezone used.
- **FR-014**: The dashboard MUST provide an explicit refresh action or equivalent mechanism and MUST show when the displayed data was last successfully loaded.
- **FR-015**: If the backend is unavailable, access is denied, or returned data is invalid, the dashboard MUST show a clear error or unavailable state and MUST NOT imply that stale or partial data is current.
- **FR-016**: Dashboard projections MUST preserve the one-to-one CoverageCase-to-CallOff relationship and MUST not create a CallOff to fill missing data.
- **FR-017**: The dashboard MUST use the existing employee identity and foreign-key relationship. In the current repository schema, the employee reference is `staff_id`; if a source projection names it `caretaker_id`, it MUST map to that same stable employee identity rather than creating a second identity.
- **FR-018**: Dashboard views MUST display opaque `staff_id` and `shift_id` references only; they MUST NOT display employee names or employee codes.

### Key Entities

#### CoverageCase

One inbound call-off interaction or Phase 1 simulation, including cases stopped before a CallOff can be recorded.

| Field | Constraint and dashboard treatment |
|---|---|
| `case_id` | Stable, nonblank primary key; shown as the case reference. |
| `source` | `phase1_simulation` or `phase2_retell`. |
| `source_event_key` | Required and unique within `source`; used by the backend to deduplicate retries and not displayed. |
| `provider_call_id` | Nullable and unique when present; not displayed by default. |
| `caretaker_id` / `staff_id`, `shift_id` | Nullable until verification and shift confirmation; when present identify the originally assigned employee and shift. The current repository schema uses `staff_id` as the employee foreign key. |
| `state` | `verifying`, `needs_review`, `searching`, `offering`, `filled`, or `escalated`. |
| `opened_at`, `updated_at` | Required UTC timestamps; rendered in the configured Carecenter timezone. |
| `escalation_reason` | Required for `needs_review` or `escalated`; raw free-form text is not returned in dashboard projections. |

#### CallOff

A confirmed absence created only after employee verification, shift read-back, and explicit confirmation.

| Field | Constraint and dashboard treatment |
|---|---|
| `call_off_id` | Stable, nonblank primary key. |
| `case_id` | Required unique foreign key to CoverageCase. |
| `staff_id`, `shift_id` | Required; must match the verified case and employee originally assigned to the shift. |
| `reason_category` | Optional controlled category; free-form sensitive detail is not stored or displayed. |
| `confirmed_at` | Required UTC timestamp; rendered in the configured Carecenter timezone. |
| `idempotency_key` | Required and unique per confirmed call-off operation; never returned to the dashboard. |

The CoverageCase and CallOff model constraints and workflow semantics are authoritative. In particular, a CoverageCase without a confirmed CallOff is never represented as a confirmed absence. The existing model documentation is [feature 001's CoverageCase and CallOff definition](../001-automated-shift-coverage/spec.md#coveragecase).

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all seeded test cases, each persisted CoverageCase appears exactly once in the case view, including cases that have no CallOff.
- **SC-002**: In all seeded test cases, only persisted CallOff records appear in the confirmed-call-off view; no case without a CallOff is labeled or counted as a confirmed absence.
- **SC-003**: In 100% of projection tests, CallOff-to-case, employee, and shift references match the stored foreign keys; missing nullable case references remain visibly unavailable.
- **SC-004**: In security/projection tests, zero displayed or returned dashboard fields contain an idempotency key, employee name or code, phone number, raw transcript, credential, or raw escalation reason.
- **SC-005**: In all failure tests, backend errors or invalid data are reported as unavailable/error states and stale data is not labeled current.
- **SC-006**: Reviewers can identify the dashboard's active time zone, last successful refresh time, selected case state filter, and matching result count without inspecting logs or storage.
- **SC-007**: The dashboard has no in-app login form, and deployment checks confirm the no-login dashboard is not reachable outside its approved trusted access boundary.

## Assumptions

- The dashboard is an operational read-only view, not a workflow control surface; changes remain the responsibility of authorized backend operations and human procedures.
- The source of truth is the existing shared coverage data model. In the current repository's SQLite schema the CoverageCase employee foreign key is `staff_id`; `caretaker_id` in a dashboard projection refers to that same employee identity.
- The API/data interface needed to provide dashboard projections may need to be added; this specification does not assume the caretaker CRUD API already exposes coverage cases or call-offs.
- A missing in-dashboard login screen does not mean public access. Deployment uses a trusted private network/VPN or source-IP allowlist; this dashboard does not rely on an upstream login gateway.
- Dashboard rows show opaque staff and shift IDs only, not employee names or codes.
- Case date-range filters use the CoverageCase `opened_at` timestamp.
- Synthetic staff, case, and call-off records are used for development and demonstration until data use is explicitly authorized.
- The operational Carecenter timezone and data-retention policy are provided by approved deployment configuration and are not invented by this feature.

## Clarifications

### Resolved on 2026-12-27

- **No-login access boundary**: Use a trusted private network/VPN or an explicitly allowlisted source IP. Do not expose the dashboard publicly.
- **Employee display**: Show opaque staff IDs only; do not display employee names or employee codes.
- **Case date filter**: Filter cases by `opened_at`.
