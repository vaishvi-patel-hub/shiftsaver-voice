# Quickstart: Caretaker Record Dashboard

**Feature**: [spec.md](./spec.md)
**Plan**: [plan.md](./plan.md)

## Safety and Access Boundary

The dashboard has no built-in login screen. Run it locally or restrict remote
access to a trusted private network/VPN or explicitly allowlisted source IP.
Do not bind it to a public interface or expose it through Nginx without that
restriction. Use synthetic data only until employee-data use is authorized.

The Streamlit process calls the existing FastAPI service. It does not access the
SQLite file directly. Its API key is server-side configuration and must never
be added to UI code, browser-visible state, or logs.

## Prerequisites

- Python 3.12 and `uv`.
- The existing ShiftSaver Voice FastAPI project and persistent SQLite database.
- Separate service/admin API keys as required by the existing API. The dashboard
  uses the service key for GET requests only.
- An approved Carecenter IANA timezone.
- A trusted local/private network/VPN or source-IP allowlist for remote access.

## Local Development

From `my-project/`, install the project after the implementation adds Streamlit
to its dependency manifest:

```bash
uv sync --python 3.12 --extra dev
```

Configure the existing API as described in the
[caretaker API quickstart](../002-caretaker-record-api/quickstart.md), then start
the API on loopback. Keep the service key in the server environment:

```bash
export CARETAKER_API_BASE_URL="http://127.0.0.1:8000"
export CARETAKER_SERVICE_API_KEY="<service-key-from-api-configuration>"
export CARETAKER_CARECENTER_TIMEZONE="America/Chicago"
```

### Optional synthetic dashboard data

Before starting FastAPI, in the same terminal where you configured the API's
database, Carecenter, and distinct service/admin keys, seed a local development
database:

```bash
.venv/bin/python scripts/seed_dashboard_demo.py --confirm-demo-data
```

This adds six synthetic coverage cases across all supported states and two
confirmed call-offs. It uses no real phone numbers and refuses to seed a
database that already contains dashboard-demo records. Do not run this against
a production or shared database.

Start the dashboard on loopback:

```bash
.venv/bin/python -m streamlit run src/shiftsaver_voice_api/dashboard/app.py \
  --server.address 127.0.0.1 \
  --server.port 8501
```

Open `http://127.0.0.1:8501` locally. The dashboard must not render a login
screen. API keys are sent only by the Streamlit server to the FastAPI service.

## Deployment Shape

- Run FastAPI and Streamlit as separate managed processes on the API host or
  approved private hosts.
- Configure Streamlit to listen on loopback/private networking only.
- Use Nginx only after the network or reverse-proxy source-IP allowlist has
  been configured.
- Keep the dashboard-to-API connection on loopback/private networking or HTTPS.
- Keep SQLite readable/writable only by the API service account.
- Do not publicly expose port `8501` or `8000`; do not send keys over public
  plain HTTP.
- Omit query strings and credentials from access/application logs.

## Verification

Run the focused and full test suites after implementation:

```bash
.venv/bin/python -m pytest tests/unit/test_coverage_projections.py \
  tests/unit/test_dashboard_configuration.py \
  tests/unit/test_dashboard_api_client.py \
  tests/unit/test_dashboard_cases_view.py \
  tests/unit/test_dashboard_call_offs_view.py \
  tests/unit/test_dashboard_case_detail_view.py \
  tests/integration/test_coverage_dashboard_queries.py \
  tests/contract/test_coverage_dashboard_api.py \
  tests/e2e/test_coverage_dashboard.py -q
.venv/bin/python -m pytest -q
```

Use seeded synthetic cases covering all supported states, cases with no CallOff,
confirmed CallOffs, nullable employee/shift references, and escalation states.
Verify that the dashboard never labels a case without a persisted CallOff as a
confirmed absence.

Before any pilot, verify the private network/VPN or source-IP allowlist externally and confirm
that prohibited fields (phone numbers, `source_event_key`, `idempotency_key`,
employee names/codes, raw escalation text, transcripts, and credentials) are absent from API
responses, rendered UI, and logs.
