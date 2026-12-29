# ShiftSaver Voice

**Software Requirements Document**  
**Senior Living Staff Call-Off & Coverage Voice Agent**

**Version:** 1.0 — Draft for stakeholder review  
**Date:** 23 December 2026

## 1. Executive summary

ShiftSaver Voice is a phone-first AI agent designed to automate staff call-offs and shift coverage in senior living communities.

When a caregiver or other care staff member calls off a scheduled shift, the agent verifies the employee, records the absence, identifies eligible replacement staff, contacts them sequentially, and books the first confirmed acceptance.

The system evaluates staff availability, required certifications, role qualifications, scheduled hours, rest periods, and overtime limits before making an offer.

If coverage cannot be secured before a defined deadline, the agent escalates the situation to the appropriate supervisor or staffing coordinator.

Staff interact with the system through ordinary spoken phone calls rather than a mobile application, portal, or chat interface.

### Business goals

- Reduce the time supervisors spend handling unexpected call-offs and contacting replacement staff.
- Secure replacement coverage faster, including overnight, weekend, and holiday shifts.
- Reduce unfilled shifts and minimize disruptions to resident care.
- Avoid unnecessary overtime and expensive agency staffing.
- Ensure replacement staff meet the required qualifications and certifications.
- Return valuable time to supervisors so they can focus on community operations and resident needs.

> This is a proposed solution, not a statement of an existing senior living organization deployment or staffing policy.

## 2. Scope and boundaries

### In scope (MVP)

- Inbound natural-language call-off for caregiver and other approved care staff roles.
- Employee verification and scheduled-shift confirmation.
- Deterministic eligibility checks based on role, certifications, availability, and staffing policies.
- Candidate ranking using configurable and explainable criteria.
- Sequential outbound phone offers to eligible replacement staff.
- Accept, decline, no-answer, and voicemail handling.
- Conflict prevention and transactional shift booking.
- Supervisor escalation when coverage cannot be secured.
- Audit history, call outcomes, and a Streamlit dashboard.
- Synthetic staff roster and schedule for development and demonstration.

### Out of scope for MVP

- Payroll processing.
- Agency staffing procurement.
- Automated overtime approval.
- Unapproved changes to corporate workforce-management systems.
- Staff mobile applications or text-based chat.
- Keypad-dependent workflows.
- Automatic employee discipline or attendance adjudication.
- Automated clinical decisions or resident care recommendations.
- Automated legal or regulatory eligibility determinations.

## 3. Users and stakeholders

| Actor | Responsibility |
|---|---|
| Caregiver / care staff member | Reports inability to work a scheduled shift and confirms shift details by voice. |
| Available replacement staff member | Receives a spoken shift offer and accepts or declines. |
| Supervisor / staffing coordinator | Handles exceptions, policy overrides, and unresolved staffing gaps. |
| Administrator | Maintains employee records, certifications, roles, staffing rules, escalation contacts, and access permissions. |

## 4. End-to-end workflow

1. A caregiver calls the designated community phone number and explains that they cannot attend their scheduled shift.
2. The agent verifies the caller using approved identity-verification factors.
3. The backend retrieves the employee's scheduled shift.
4. The agent reads back the shift details, including the community, role, date, and working hours, and obtains confirmation.
5. The backend records the call-off once, generating a unique event ID and audit record.
6. The backend identifies eligible replacement staff based on role requirements, certifications, availability, shift conflicts, rest periods, and overtime limits.
7. Eligible candidates are ranked using deterministic and explainable rules.
8. The agent calls the highest-ranked candidate and describes the community, required role, shift date, start time, and end time.
9. The candidate explicitly accepts or declines the offer.
10. A decline, voicemail, unanswered call, or timeout is recorded before the next candidate is contacted.
11. Before confirming an acceptance, the backend revalidates eligibility and attempts an atomic shift booking.
12. The first valid acceptance triggers a confirmed booking and schedule update.
13. Outbound outreach stops after a successful booking.
14. If the candidate list is exhausted or the coverage deadline is reached, the supervisor is contacted and the incident is flagged for human intervention.

## 5. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Accept inbound speech calls without keypad or app dependency. | Must |
| FR-02 | Verify the caller before disclosing private schedule details or recording a call-off. | Must |
| FR-03 | Identify and confirm the exact shift, community, role, date, and time. | Must |
| FR-04 | Persist call-offs with a unique event ID and audit timestamp; prevent duplicate records. | Must |
| FR-05 | Filter candidates by role qualifications, certifications, availability, shift overlap, rest periods, and overtime rules. | Must |
| FR-06 | Rank eligible candidates deterministically with explainable reasons. | Must |
| FR-07 | Place outbound offers one at a time, respecting approved contact windows and retry limits. | Must |
| FR-08 | Detect and log acceptance, decline, no-answer, voicemail, and failed calls. | Must |
| FR-09 | Revalidate eligibility and atomically book the first confirmed acceptance. | Must |
| FR-10 | Notify the successful employee and update the shift coverage status. | Must |
| FR-11 | Escalate on candidate exhaustion, time cutoff, verification failure, or critical error. | Must |
| FR-12 | Display call-offs, call attempts, outcomes, transcripts, and coverage status in a dashboard. | Must |
| FR-13 | Allow authorized supervisors to review incidents and perform manual intervention. | Should |
| FR-14 | Support role-specific certification requirements and community-specific staffing needs. | Should |

## 6. Eligibility and ranking rules

### Hard filters

A candidate must pass every applicable hard filter before receiving an offer:

- Active employee status.
- Correct role and required qualifications.
- Valid certifications or training required for the shift.
- Explicit availability for the requested shift.
- No overlapping scheduled shift.
- Sufficient minimum rest between shifts.
- Weekly hours and overtime within approved limits.
- Permission to contact the employee.
- Eligibility to work at the relevant community or approved location.

A failed hard filter cannot be overridden by a ranking score.

### Proposed weighted ranking

After filtering, rank eligible candidates using:

| Factor | Weight |
|---|---:|
| Availability confidence | 30% |
| Overtime headroom | 25% |
| Relevant role experience and qualifications | 20% |
| Proximity or travel feasibility | 15% |
| Equitable distribution of additional shifts | 10% |

All weights, thresholds, and eligibility rules must be configurable and require management approval.

The system must log the reason for each candidate exclusion and ranking decision.

Immediately before booking, recheck schedule conflicts, certifications, hours, and rest requirements. Acquire a shift-level lock or use a transactional compare-and-set operation.

A second acceptance must not create duplicate coverage for the same shift.

## 7. Voice experience and conversation requirements

- Use brief, natural spoken prompts suitable for employees calling during overnight, weekend, and holiday shifts.
- Ask one question at a time and read back critical shift details.
- Support interruptions, silence, corrections, repeated answers, and speech-recognition uncertainty.
- Never claim a shift is filled until the booking API confirms success.
- Include the community, role, shift date, start time, and end time in replacement offers.
- Include approved pay information only when configured and authorized.
- Ask for an explicit yes or no before accepting an offer.
- On voicemail, do not disclose sensitive employee or staffing details; record the outcome and continue according to policy.
- If identity is uncertain, stop self-service processing and escalate without revealing private schedule information.
- Clearly identify the system as an automated voice assistant.
- Follow approved call-recording and consent disclosures.
- Keep conversations short to minimize delays in finding coverage.
- If a staffing issue may affect immediate resident safety, follow the approved human escalation procedure rather than treating a successful replacement booking as a substitute for immediate operational action.

## 8. Architecture and responsibilities

| Layer | Responsibility |
|---|---|
| Phone network | Handle inbound and outbound ordinary telephone calls. |
| Retell AI | Provide voice interaction, ASR/STT, TTS, call handling, function invocation, and event delivery. |
| Python / FastAPI | Verify callers, retrieve shifts, log call-offs, validate certifications, filter and rank candidates, book shifts, escalate issues, and handle webhooks. |
| Data store | Store staff records, certifications, rosters, schedules, eligibility rules, call states, booking transactions, and audit logs. |
| Streamlit | Provide an authorized operational dashboard for supervisors and administrators. |

**Design principle:** Retell is the mouth and ears; Python is the brain.

The language model must not independently decide employee eligibility, certification compliance, overtime compliance, identity verification, or final booking.

All eligibility decisions and booking operations must be handled by deterministic backend logic.

## 9. Backend API and function contracts

| Function / endpoint | Inputs (illustrative) | Output |
|---|---|---|
| `verify_caller` | `call_id`, `employee_identifier`, `verification_evidence` | `verified`, `staff_id`, `reason` |
| `get_shift` | `staff_id`, `shift_reference` | `shift_id`, `community`, `role`, `start`, `end`, `status` |
| `log_call_off` | `shift_id`, `staff_id`, `reason_category`, `idempotency_key` | `call_off_id`, `status` |
| `get_candidates` | `shift_id`, `current_time` | Ranked eligible staff IDs and reason codes |
| `book_shift` | `shift_id`, `candidate_id`, `acceptance_call_id`, `idempotency_key` | `booked`, `booking_id`, or `conflict` |
| `POST /webhooks/retell` | Signed event payload | Acknowledgment and persisted event |

All mutating endpoints must:

- Validate structured payloads with Pydantic.
- Authenticate requests.
- Use idempotency keys.
- Return explicit error codes.
- Verify webhook signatures and implement replay protection according to the selected platform integration.
- Revalidate eligibility before any final booking operation.

## 10. Data requirements

### Staff

ID, name, phone number, community affiliation, role, certifications, training qualifications, employment status, contact preferences, availability, scheduled hours, and approved overtime cap.

### Shift

ID, community or unit, role, required certifications, start and end times with time zone, assigned staff, minimum staffing requirements, and coverage status.

### Call-off

Event ID, source call, verified staff ID, affected shift, reason category, timestamps, state, and escalation details.

### Outbound attempt

Candidate, sequence, call ID, attempt time, outcome, transcript reference, and disposition.

### Booking

Shift, accepted staff, confirmation time, transaction status, and audit record.

Use twelve fictional staff records and one week of synthetic shifts for the prototype.

The synthetic dataset must include:

- Different care roles and certification requirements.
- Employees approaching their overtime limits.
- Employees with overlapping shifts.
- Employees with insufficient rest between shifts.
- Employees missing required certifications.
- Employees unavailable for the requested shift.
- Duplicate call-offs.
- Simultaneous acceptance attempts.
- Overnight, weekend, and holiday shifts.
- Multiple communities or units where applicable.

Do not use real employee or resident data in demonstrations without authorization.

## 11. State model and exceptions

### Call-off states

`RECEIVED → VERIFYING → LOGGED → SEARCHING → OFFERING → FILLED or ESCALATED`

Also support `FAILED_REVIEW` for incomplete verification or cases requiring human review.

### Outbound attempt states

`QUEUED`, `DIALING`, `ANSWERED`, `ACCEPTED`, `DECLINED`, `VOICEMAIL`, `NO_ANSWER`, `FAILED`

### Exception handling

- **Dropped inbound call after logging:** Resume safely; do not duplicate the call-off.
- **Candidate accepts after another candidate books:** Politely state that the shift is no longer available.
- **Duplicate or out-of-order webhook:** Deduplicate and reconcile from persisted state.
- **Schedule changes during outreach:** Revalidate eligibility before each offer and booking.
- **Certification becomes invalid or expires:** Exclude the employee from the affected shift and record the reason.
- **No candidates or cutoff reached:** Escalate promptly to the supervisor.
- **Repeated API failure or invalid verification:** Escalate promptly.
- **Immediate staffing or resident safety concern:** Notify the designated human supervisor according to the approved escalation procedure.

## 12. Security, privacy, and policy controls

- Use role-based dashboard access.
- Encrypt data in transit and protect credentials.
- Apply least-privilege access to employee phone numbers, certifications, and schedules.
- Protect resident information and avoid collecting unnecessary resident data.
- Configure retention, transcript redaction, and access logging.
- Require management approval for verification methods, overtime thresholds, rest requirements, certification rules, and calling windows.
- Review applicable call-recording consent, automated dialing, employment, healthcare privacy, and data-protection requirements before a pilot.
- Obtain legal and organizational approval.
- Do not allow unsupervised overrides of staffing, labor, or certification rules.
- Require human review for disputed or ambiguous cases.
- Maintain an audit trail of call-offs, candidate exclusions, offers, acceptances, bookings, and escalations.

## 13. Nonfunctional requirements and acceptance criteria

| Area | Acceptance test / target |
|---|---|
| Reliability | Duplicate webhook and dropped-call tests produce one call-off and at most one booking. |
| Correctness | No employee missing a required qualification or certification receives an offer. |
| Voice usability | Complete an inbound call-off without typing or keypad interaction; handle interruptions and corrections. |
| Availability | Support the intended overnight, weekend, and holiday operating periods. |
| Escalation | Notify the supervisor when no candidate qualifies, a cutoff is reached, or a critical error occurs. |
| Observability | Every attempt has a timestamp, outcome, and traceable call-off ID. |
| Latency | Measure turn response time and outbound start delay; set a numerical SLA after the pilot baseline. |
| Security | Unauthorized requests fail; verification failure exposes no private shift details. |
| Accessibility | Use clear spoken language, repeat or clarify prompts, and provide human handoff. |
| Staffing integrity | Concurrent acceptance tests never create duplicate coverage or bypass eligibility checks. |

## 14. Delivery plan and test milestones

1. **Phase 1:** Implement FastAPI JSON endpoints, Pydantic validation, a tunnel, and a Retell test call.
2. **Phase 2:** Add five custom-function JSON schemas and the employee verification policy.
3. **Phase 3:** Create a synthetic senior living staff roster and schedule, deterministic eligibility and ranking logic, and at least five unit tests.
4. **Phase 4:** Implement inbound and outbound voice scripts, a sequential dialer, state persistence, and transactional shift booking.
5. **Phase 5:** Build Streamlit tables and filters, call audit views, coverage monitoring, an end-to-end demonstration, and failure testing.

### 14.3 Deploy Staff API to AWS EC2 (Ubuntu) over SSH

> **Prototype deployment only:** The currently implemented service is the
> caretaker-record API; it is not yet the complete Retell voice and shift
> coverage system. Use synthetic data only. Do not use production employee data
> until the stakeholder decisions in Section 15 and the security controls below
> are approved.

The API requires Python 3.12 and the environment variables documented in the
[caretaker API quickstart](./my-project/specs/002-caretaker-record-api/quickstart.md).
Keep Uvicorn bound to loopback and use ngrok tunneling for secure remote access.
Do not expose port 8000 publicly or send API keys over plain HTTP.

1. **Connect to the Ubuntu instance.** Restrict the EC2 security group's SSH
   rule to your administrator IP before connecting:

   ```bash
   chmod 400 /path/to/your-ec2-key.pem
   ssh -i /path/to/your-ec2-key.pem ubuntu@ec2-18-220-248-57.us-east-2.compute.amazonaws.com
   ```

2. **Install the required system packages and create a service account:**

   ```bash
   sudo apt update
   sudo apt install -y git
   sudo adduser --system --group --home /opt/shiftsaver-voice --shell /usr/sbin/nologin shiftsaver
   ```

3. **Deploy the repository.** Push the API source and lockfile to your approved
   repository first, then check it out using an approved SSH deploy key or
   deployment mechanism. Do not place a GitHub access token in a clone URL.
   Ensure the checkout contains `my-project/`:

   ```bash
   sudo -u shiftsaver git clone <YOUR_REPOSITORY_URL> /opt/shiftsaver-voice/repo
   ```

   Install `uv` for the `shiftsaver` account using the official
   [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/),
   then provision Python and install the locked runtime dependencies:

   ```bash
   sudo -u shiftsaver -H /opt/shiftsaver-voice/.local/bin/uv python install 3.12
   sudo -u shiftsaver -H sh -c 'cd /opt/shiftsaver-voice/repo/my-project && /opt/shiftsaver-voice/.local/bin/uv sync --locked --no-dev'
   ```

4. **Create private runtime configuration.** Create
   distinct, randomly generated service and administrator API keys. Do not use
   the example keys from development or commit secrets:

   ```bash
   sudo install -o root -g shiftsaver -m 0640 /dev/null /etc/shiftsaver-voice.env
   sudoedit /etc/shiftsaver-voice.env
   ```

   `UTC` and the demo identity are for synthetic demonstrations only. Obtain
   approval for the operational Carecenter timezone, audit retention, key
   lifecycle, and staffing policies before production use.

5. **Run the API as a systemd service.** Create
   `/etc/systemd/system/shiftsaver-voice-api.service`:

   ```ini
   [Unit]
   Description=ShiftSaver Voice caretaker API
   Wants=network-online.target
   After=network-online.target

   [Service]
   User=shiftsaver
   Group=shiftsaver
   WorkingDirectory=/opt/shiftsaver-voice/repo/my-project
   EnvironmentFile=/etc/shiftsaver-voice.env
   ExecStart=/opt/shiftsaver-voice/repo/my-project/.venv/bin/uvicorn shiftsaver_voice_api.main:app --host 127.0.0.1 --port 8000 --no-access-log
   Restart=on-failure
   RestartSec=5
   UMask=0077
   NoNewPrivileges=true
   PrivateTmp=true
   ProtectSystem=strict
   ProtectHome=true

   [Install]
   WantedBy=multi-user.target
   ```

   Enable it and check its status:

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now shiftsaver-voice-api
   sudo systemctl status shiftsaver-voice-api
   curl --fail http://127.0.0.1:8000/openapi.json
   ```

6. **Secure remote access with ngrok.** For remote access to the API, use ngrok tunneling (see Section 15). Keep the API bound to loopback (`127.0.0.1:8000`) and do not expose it directly to the public internet. Use ngrok's authentication and security features to protect the public tunnel URL.

7. **Verify the deployment** with synthetic records and the service/admin
   keys, following the create and lookup examples in the quickstart. Check
   service logs with `sudo journalctl -u shiftsaver-voice-api`; never include
   keys, phone numbers, or request bodies in logs or support tickets.

### 14.4 Run the operations dashboard

The read-only Streamlit dashboard is available at
[`my-project/specs/003-caretaker-record-ui/quickstart.md`](./my-project/specs/003-caretaker-record-ui/quickstart.md).
The dashboard has no login screen; its API service key stays in the server environment.

For local development, bind Streamlit to `127.0.0.1`. For remote access during development, use ngrok tunneling (see Section 15). For production deployments, keep the Streamlit listener private and allow access only through a VPN/private network or an explicitly configured source-IP allowlist on the network boundary. Do not expose port `8501` publicly or route an unauthenticated public request to Streamlit. Use synthetic data until employee data access and retention policies are approved.

## 15. Local Development with ngrok tunnel

For local development and testing, you can expose your local apps, APIs, and services to the internet using ngrok. This creates a secure public URL that tunnels traffic to your local machine, acting as a cloud networking gateway for routing and protecting traffic.

### 15.1 Install ngrok

Download and install ngrok from [https://ngrok.com/download](https://ngrok.com/download):

```bash
# macOS (using Homebrew)
brew install ngrok/ngrok/ngrok

# Linux
wget https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-amd64.zip
unzip ngrok-v3-stable-linux-amd64.zip
sudo mv ngrok /usr/local/bin
```

### 15.2 Authenticate with ngrok

Sign up for a free ngrok account at [https://dashboard.ngrok.com](https://dashboard.ngrok.com) and retrieve your authentication token:

```bash
ngrok config add-authtoken <YOUR_AUTH_TOKEN>
```

### 15.3 Expose the FastAPI backend

Start your local FastAPI service (default port 8000), then create a tunnel:

```bash
ngrok http 8000
```

ngrok will display a public URL like `https://abc123def456.ngrok.io` that forwards all traffic to your local `http://127.0.0.1:8000`.

**Important security notes:**
- The ngrok URL is public; protect sensitive endpoints with authentication headers or API keys.
- Do not commit ngrok URLs in code; they change on each restart unless using a reserved domain.
- Keep your ngrok authentication token and paid plan details private.
- Use API keys to protect routes as documented in Section 12 (Security, privacy, and policy controls).

### 15.4 Expose the Streamlit dashboard

For testing the dashboard from remote locations during development, expose Streamlit (default port 8501):

```bash
ngrok http 8501
```

Access the dashboard at the public ngrok URL. The dashboard has no built-in login; protect access using:
- VPN or private network for production deployments.
- ngrok's paid authentication or IP allowlisting features during development.
- Restrict actual API access to authorized service keys only.

### 15.5 Webhook and Retell integration

When using Retell AI webhooks or external services:

1. Start your local FastAPI service with the ngrok tunnel pointing to port 8000.
2. Configure your Retell webhook URL as `https://<your-ngrok-subdomain>.ngrok.io/webhooks/retell`.
3. Verify the webhook signature using the secret from Retell to prevent replay attacks.
4. Use the ngrok URL only during development; deploy to a production domain before pilot use.

**Example:**

```bash
# Terminal 1: Start the API
cd shiftsaver-voice && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: Expose via ngrok
ngrok http 8000

# Then configure Retell webhook as:
# https://abc123def456.ngrok.io/webhooks/retell
```

## 16. Open decisions for stakeholder approval

- Authorized workforce-management or scheduling system and whether write-back integration is available.
- Employee verification factors and the failure escalation path.
- Exact role, certification, training, and qualification requirements.
- Overtime, minimum rest, maximum shift length, and weekly working-hour policies.
- Candidate contact order, retry count, calling hours, and cutoff before shift start.
- Supervisor contact hierarchy and escalation service-level target.
- Whether employees can be contacted across multiple communities.
- Recording and consent language, transcript retention, and privacy requirements.
- How immediate staffing shortages affecting resident care should be escalated.
- Pilot communities, success metrics, and baseline staffing costs.

## 17. Glossary

- **Call-off:** Employee reports inability to work an assigned shift.
- **Shift:** Scheduled work block with date, times, community, and role.
- **Community:** Senior living facility or designated care location.
- **Caregiver:** Employee responsible for providing approved resident care services.
- **Certification:** Credential or qualification required for a particular role or shift.
- **Coverage:** Assignment of an eligible employee to an unfilled shift.
- **Peak period:** Higher staffing-demand interval.
- **OT:** Overtime.
- **Rest / turnaround:** Minimum time between shifts.
- **ASR / STT:** Speech recognition.
- **TTS:** Speech synthesis.
- **Webhook:** Event HTTP callback.
- **Idempotency:** Repeating a request has no additional effect.
- **Escalation:** Transfer of an unresolved staffing decision to a human supervisor.

## Development setup

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source ~/.zshrc

uv python install 3.15
uv run --python 3.15 python --version

uv tool install specify-cli
specify init . --integration copilot
```