# Research: Caretaker Record Dashboard

**Feature**: [spec.md](./spec.md)
**Plan**: [plan.md](./plan.md)

## Decisions

### 1. Keep SQLite behind the existing FastAPI service

**Decision**: Add read-only API routes and repository queries to the existing service. Streamlit must not open the SQLite database file.

**Evidence**:

- The existing service owns the SQLite connection and initializes the shared schema in `src/shiftsaver_voice_api/database/connection.py`.
- The existing migration already defines `coverage_cases` and `call_offs` with their foreign keys and uniqueness constraints.
- Feature 003 explicitly requires a backend data interface and prohibits direct dashboard database access.

**Alternatives considered**:

- Let Streamlit query SQLite directly: rejected because it bypasses API authorization, audit behavior, and the intended service/data-store responsibility boundary.
- Add a separate dashboard database: rejected because it duplicates the existing source of truth and risks divergent case and call-off states.

### 2. Authenticate dashboard API calls with the existing service key

**Decision**: The Streamlit server calls the new GET endpoints with `X-API-Key` using `CARETAKER_SERVICE_API_KEY` and the existing `httpx` dependency, promoted from development-only to runtime. Keep the key in protected server-side environment configuration; never put it in browser-visible state or rendered output.

**Evidence**:

- Existing `src/shiftsaver_voice_api/security/dependencies.py` distinguishes a service key (GET-only) from administrator access.
- The requested dashboard is read-only and has no in-app login screen.
- The spec requires an authorized backend interface and a trusted deployment boundary.

**Alternatives considered**:

- Embed an administrator key: rejected because the dashboard needs only reads and must preserve least privilege.
- Add a dashboard username/password form: rejected because it conflicts with the requested no-login-screen behavior.
- Expose a public unauthenticated API/dashboard: rejected because the data includes employee and staffing information.

### 3. Enforce access outside the dashboard UI

**Decision**: Bind Streamlit to loopback or a private interface and restrict remote access to a trusted private network/VPN or explicitly allowlisted source IP at the network or reverse-proxy boundary. Do not rely on an upstream login gateway for this feature.

**Evidence**:

- The constitution limits dashboard data to authorized supervisors and administrators and requires least-privilege protection.
- The feature specification explicitly distinguishes no dashboard login screen from public unauthenticated access and selects a private network/VPN or source-IP allowlist.

**Alternatives considered**:

- Rely on the absence of a login screen as access control: rejected; it grants no authorization protection.
- Expose Streamlit directly to the public internet: rejected.

### 4. Treat CoverageCase and CallOff as separate persisted entities

**Decision**: Query CoverageCase rows independently, then left-join the unique related CallOff for case details. Build the confirmed-call-off view from CallOff records. Never infer or synthesize a CallOff from a case state.

**Evidence**:

- Feature 001 defines a CoverageCase for every inbound interaction, including interactions stopped before confirmation.
- CallOff is created only after verification, shift read-back, and explicit confirmation.
- The SQLite schema gives `call_offs.case_id` a unique foreign key to `coverage_cases.case_id`.

**Alternatives considered**:

- Treat states such as `searching` or `filled` as proof that a CallOff exists: rejected because state does not replace the required persisted CallOff record.
- Use an inner join for the case list: rejected because cases without a CallOff must remain visible.

### 5. Preserve existing employee identity and filter projections in the API

**Decision**: Keep `staff_id` as the employee foreign key in the current repository schema. If a client-facing projection uses `caretaker_id`, map it to the same stable employee identity. Show opaque staff IDs only; do not project employee names or codes. Omit source-event keys, idempotency keys, raw escalation text, phone numbers, and transcripts.

**Evidence**:

- The current SQLite migration uses nullable `coverage_cases.staff_id` and required `call_offs.staff_id`.
- The supplied UI data-model description uses `caretaker_id`; the current project data model and migration use `staff_id`.
- The feature spec forbids exposing sensitive fields from dashboard projections.

**Alternatives considered**:

- Rename `staff_id` or create a separate caretaker ID: rejected because this would break shared employee identity and require unrelated migrations.
- Return full database rows and hide selected fields in Streamlit: rejected because sensitive values would still be sent to the dashboard process and increase accidental exposure risk.

### 6. Filter by case open time and render timestamps in the configured timezone

**Decision**: Case date filters use `opened_at`. API responses contain UTC ISO 8601 timestamps; Streamlit formats them using the configured Carecenter timezone and displays the timezone label.

**Evidence**:

- Existing feature data-model conventions store timestamps as UTC instants and use the Carecenter timezone for display.
- Existing configuration validates the IANA timezone at service startup.

**Alternatives considered**:

- Use the browser or host's local timezone implicitly: rejected because it can differ from the Carecenter and make shift/call-off times ambiguous.
- Invent a production timezone default: rejected; operational timezone remains approved configuration.

## Integration Findings

- Existing `GET /caretaker` returns one active caretaker by mobile number; it does not expose coverage cases or call-offs.
- Existing API-key middleware already supports service-key-only reads.
- Existing database tables provide the required CoverageCase and CallOff source records; the dashboard should not introduce duplicate persistence entities.
- The current caretaker API's audit helper records read actions, but its audit table does not have a dedicated case identifier. The implementation must follow the existing audit policy and avoid claiming case-level audit detail unless the audit schema is explicitly extended and approved.
- Streamlit is not currently listed as a project dependency. Add it to the project dependency manifest and lockfile during implementation, promote the existing development-only `httpx` dependency to runtime, and use the repository's normal `uv` workflow.

## Open Deployment Assumptions

- The owner of the EC2/Nginx deployment will provide the approved private network/VPN or source-IP allowlist for the dashboard.
- The API base URL will be configured for server-to-server use; production must use HTTPS.
- Record volume and a numerical latency target have not been specified. If measured volume requires pagination or caching, define limits and freshness semantics before enabling either.
- Dashboard audit retention follows existing stakeholder-approved policy; employee names and codes are not displayed in this feature.
