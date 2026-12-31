# ShiftSaver Voice

An AI phone agent that takes caregiver call-offs and phones replacements until the shift is filled.
Retell AI handles the voice (mouth and ears). This Python code is the brain. A Streamlit dashboard lets a supervisor watch everything live.

> All data is synthetic. The system can only dial numbers listed in `ALLOWED_DIAL_NUMBERS`.
> By default it runs in **dry-run mode**: no real calls or texts are sent.

## How it fits together

```
 Caller / Retell AI ──►  FastAPI backend (app/)  ◄──  Streamlit dashboard (dashboard/)
   (voice + prompts)      port 8000                    port 8501
                          ├─ ranking: who to call next
                          ├─ verification: PIN / one-time code
                          └─ state saved in data/state/
```

## Run it locally (5 minutes)

### Prerequisites

**To run locally (required)**

| Need | Version | Check | Install |
|---|---|---|---|
| Git | any recent | `git --version` | https://git-scm.com/downloads |
| Python | 3.10 or newer (3.12 tested) | `python3 --version` | https://www.python.org/downloads (Windows: tick "Add to PATH") |
| pip and venv | come with Python | `python3 -m venv --help` | Linux: `sudo apt install python3-venv python3-pip` |
| A terminal | 3 windows | | macOS Terminal, Windows PowerShell, or any Linux shell |
| Free ports | 8000 and 8501 | | Change them if busy (see Troubleshooting) |
| Internet | for `pip install` only | | |

Python packages (FastAPI, uvicorn, Streamlit, pytest and others) are installed from `requirements.txt` in step 1. No Retell account, Twilio account or phone is needed.

**For live phone tests (optional, only in "Going live")**

- A [Retell AI](https://www.retellai.com) account with an API key and a purchased phone number
- A public URL for the backend, such as [ngrok](https://ngrok.com) (free)
- Optional: a [Twilio](https://www.twilio.com) account to send real texts
- One or more real phones you are allowed to call (listed in `ALLOWED_DIAL_NUMBERS`)

### 1. Clone and set up (once)

```bash
git clone https://github.com/dchunawala/shiftsaver-voice.git
cd shiftsaver-voice

python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
python scripts/make_sample_data.py   # creates the fake roster and schedule in data/
```

The default `.env` is safe: dry-run mode, no real calls or texts.

### 2. Check it works

```bash
pytest -q                            # expect all tests to pass
python scripts/testkit.py preflight  # optional: checks config and data
```

### 3. Start the backend (Terminal 1)

```bash
cd shiftsaver-voice
source .venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

Check it: open http://localhost:8000/docs, or run `curl http://localhost:8000/health`.

### 4. Start the dashboard (Terminal 2)

```bash
cd shiftsaver-voice
source .venv/bin/activate
streamlit run dashboard/app.py       # opens http://localhost:8501
```

### 5. Pretend to be a caller (Terminal 3, no phone needed)

```bash
cd shiftsaver-voice
source .venv/bin/activate
python scripts/simulate.py inbound           # a caregiver calls off
python scripts/simulate.py answer accept     # a replacement says yes
```

Watch the dashboard update every 3 seconds.

**Reset the demo:** stop the backend and delete the `data/state/` folder.

### Troubleshooting
- `command not found: uvicorn` or `streamlit` → activate the venv: `source .venv/bin/activate`.
- `python3: command not found` → install Python 3.10+ from python.org.
- Dashboard says "Cannot reach the backend" → start the backend (step 3). If it runs elsewhere, set `SHIFTSAVER_API=http://host:port`.
- Port already in use → pick another, e.g. `--port 8001`, and set `SHIFTSAVER_API=http://localhost:8001` for the dashboard.
- Roster or schedule is empty → run `python scripts/make_sample_data.py` again.

## What is built

The Day 1 review permits exactly two Retell agents: `shiftsaver-main` for inbound calls and `shiftsaver-outbound` for Week 2 offers and supervisor alerts. Existing Week 2 logic is retained, but a live outbound agent is not required for the Week 1 inbound gate. Number bindings use Retell's `inbound_agents` / `outbound_agents` lists, not deprecated singular fields. Re-publish both prompts after updating them; `RETELL_SUPERVISOR_AGENT_ID` is no longer used.

Week 2 dispatch stops offering shifts to a caregiver after two distinct call-offs declined that community-local day, resetting at midnight. Busy/no-answer outcomes do not count. Suppression is persisted, applies to retries, and does not consume the offer budget or block supervisor alerts. See [the policy](docs/VERIFICATION_POLICY.md#week-2-outbound-decline-limit).

Minimum rest is a **10-hour hard constraint** before and after the offered shift: under 10 hours is excluded, exactly 10 hours passes. Scores cannot override it. James (`S002`) is excluded from the Memory Care scenario with only 8 hours of rest. The three ranking scenarios also run against the unchanged committed roster and schedule; see [the answer key](docs/DATA_AND_RANKING_NOTES.md).

- **Level 1:** inbound call-off with caller verification, logging and shift lookup.
- **Level 2:** ranked outbound calls one at a time, booking, text confirmations, escalation to the supervisor.
- **Level 3 (stretch):** voicemail message, callback to a still-open offer, cancel a booking, partial-shift offers, shift swaps, and one retry pass. Tunable in `config/policy.yaml`.

## Dashboard pages

Use the left menu:

On Call-offs and Call transcripts, filters appear above the summary tiles. Tile counts reflect only matching records; Call-offs' fill rate uses the matching call-offs. Both pages provide Expand all / Collapse all controls for the visible records.

Text filters update after a brief typing pause (250 ms), without Enter. Dropdowns and checkboxes update on selection.

| Page | What you see |
|---|---|
| Call-offs | Total / Filled / Open tiles, filters including Unit with an All units option, and each call-off with its ranked candidates |
| Call transcripts | Every call with summary, transcript and date/time in `TIMEZONE` (default Eastern), filterable by call ID, Call type (all/inbound/outbound), a Caller dropdown populated from inbound callers and outbound recipients, and date range using the non-editable "Call date-time" dropdown. Uses Retell's start/end time or a labelled webhook-recorded time when omitted; older records without timestamps show "Time not recorded" and are excluded when a date bound is selected. |
| Text messages | Texts sent (one-time codes, confirmations) |
| Roster | Staff list with unit, role and certification search |
| Schedule | Weekly Mon–Sun calendar by unit, open shifts highlighted |

## Project structure

| Path | What it is |
|---|---|
| `app/main.py` | FastAPI routes: `/functions/{name}` (Retell custom functions), `/webhooks/retell`, `/api/*` (dashboard) |
| `app/service.py` | Call-off logging, one-at-a-time outbound loop, booking, escalation |
| `app/ranking.py` | `rank_candidates()`: hard rules first, then a weighted score. No LLM involved |
| `app/verification.py` | Caller verification policy (matching DOB and mandatory PIN, one-time code, lockouts) |
| `app/security.py`, `app/sms.py` | PIN hashing, one-time codes, transcript screening; texts via console or Twilio |
| `app/store.py` | Loads roster/schedule JSON and writes runtime state |
| `app/retell_client.py` | Places outbound calls (dry-run + allowlist), checks webhook signatures |
| `app/config.py`, `app/models.py` | Settings read from `.env`; data models |
| `config/*.yaml` | Ranking weights and verification/dispatch policy (edit to tune behavior) |
| `data/*.json` | Synthetic roster and schedule (generated by `make_sample_data.py`); caregiver `max_acuity` is distinct from shift `acuity` |
| `retell/` | Agent prompts and custom-function definitions to paste into Retell |
| `contracts/functions.json` | Versioned shared request/response schemas, webhook fields and dashboard contract |
| `contracts/README.md` | Contract review, usage, compatibility and validation instructions |
| `docs/RETELL_CALL_OBJECT.md` | Retell call fields, event handling and Day 2 evidence requirements |
| `dashboard/app.py` | Streamlit supervisor dashboard |
| `dashboard/assets/` | Logo files |
| `.streamlit/config.toml` | Dashboard theme |
| `scripts/simulate.py` | Pretend to be Retell, for testing without a phone |
| `scripts/latency_report.py` | p50/p95 table from the call-event log |
| `scripts/testkit.py` | Preflight checks, reset, set phones, edit `.env`, show verification logs |
| `tests/` | pytest suite (ranking, verification, security, resilience, latency, flow, Level 3) |
| `testing/live_test_log.csv` | Template for logging live test calls |
| `testing/LIVE_TESTS_MULTI_PHONE.md` | Step-by-step live test scripts (several phones) |
| `testing/LIVE_TESTS_SINGLE_PHONE.md` | Same tests when you only have one phone |

## Configuration (`.env`)

Defaults in `.env.example` are safe for local use. The ones you are most likely to change:

| Setting | Meaning |
|---|---|
| `RETELL_DRY_RUN` | `true` = never place real calls (default) |
| `ALLOWED_DIAL_NUMBERS` | The only numbers the system may dial |
| `DIAL_REDIRECT_TO` | Send every outbound call to this one number (solo testing) |
| `SMS_PROVIDER` | `console` (no texts sent) or `twilio` |
| `TIMEZONE`, `SUPERVISOR_NAME`, `SUPERVISOR_PHONE` | Community settings |
| `STATE_DIR` | Where runtime state is stored (default `data/state`) |

On **Call transcripts**, use **Sync Retell transcripts** to retrieve provider transcripts for locally known calls. The backend needs `RETELL_API_KEY`; automatic dashboard refresh remains local-only. Sync never creates call-offs or replays booking/dispatch. See [provider API and latency-report instructions](docs/RETELL_CALL_OBJECT.md#retell-call-list-and-transcript-retrieval).

## Real test phones (kept out of git)

Internal `id` values such as `S001` link roster records, schedules, offers and overrides. Caregivers say their unique `employee_id`, such as `1001`, on calls. These identifiers are intentionally distinct.

The committed `data/staff.json` holds only fictional 555 numbers. For live calls, create `data/staff.local.json` (gitignored) mapping staff ids to your own phones; it overrides the roster at startup:

```json
{"S001": "+15551234567", "S009": "+15557654321"}
```

## Call-event log and latency

Every function call and webhook is appended to `data/state/call_events.jsonl` (call id, direction, timestamps, outcome, transcript, and `duration_ms` for functions). Make the p50/p95 table from real calls with `python scripts/latency_report.py`, or time an in-process run with `--bench`. Example from `--bench` (laptop, no network; Retell allows 800 ms):

| Function | Calls | p50 (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|---|
| `get_shift` | 1 | 1.2 | 1.2 | 1.2 |
| `log_call_off` | 1 | 2.4 | 2.4 | 2.4 |
| `verify_caller` | 3 | 16.0 | 17.7 | 17.7 |
| `verify_code` | 1 | 0.7 | 0.7 | 0.7 |

Replace this with numbers from the live calls before the gate.

## Going live with real calls

Start with [the Day 3 and Thursday demo runbook](docs/DEMO_RUNBOOK.md): merge readiness, the all-five integrated call, recorded happy path and three attacks, transcript checks, live latency evidence and tonight's working/cut decision. Preserve existing state and logs during witnessed calls; console SMS is not real text delivery.

Step-by-step live test scripts are in [the multi-phone guide](testing/LIVE_TESTS_MULTI_PHONE.md) and [the single-phone guide](testing/LIVE_TESTS_SINGLE_PHONE.md). Full background is in `ShiftSaver Voice Implementation Guide.md`.

1. Create the agents in Retell using the files in `retell/`.
2. Fill the `RETELL_*` values in `.env`, set `ALLOWED_DIAL_NUMBERS`, then set `RETELL_DRY_RUN=false` and `RETELL_VERIFY_SIGNATURE=true`.
3. Expose the backend publicly (for example with ngrok) and point Retell's webhook at `/webhooks/retell`.
4. Record each test call in `testing/live_test_log.csv`.

## SMS consent

ShiftSaver Voice is a personal prototype with synthetic data. Text messages (one-time verification codes and call-off confirmations) are sent through Twilio only to numbers listed in `ALLOWED_DIAL_NUMBERS`, which is the project owner's own mobile number.

- **How consent is given:** the owner is the only recipient and consents verbally and by configuring their own number in `.env`.
- **Message types:** transactional only. No marketing or promotional content.
- **Opt-out:** reply `STOP` to any message to stop receiving texts. Reply `HELP` for help.
- **Message and data rates** may apply.
- See [TERMS.md](TERMS.md) and [PRIVACY.md](PRIVACY.md).
