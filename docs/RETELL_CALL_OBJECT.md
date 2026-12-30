# Retell call object: integration reference

This is the field inventory implemented by this application, not a claim that the team has posted findings or completed a live call. Retell may include other fields; the backend preserves the fields below for the dashboard and event log.

| Field | Meaning and application use |
|---|---|
| `call_id` | Stable call identifier joining function requests, verification, offers, webhooks and transcripts. |
| `direction` | `inbound` or `outbound`; outbound records are initialized when dispatched. |
| `from_number`, `to_number` | Caller/recipient context. Caller ID is not sufficient identity proof. |
| `call_status` | Provider call status, displayed with the outcome. |
| `start_timestamp`, `end_timestamp` | Epoch **milliseconds**, converted in the community timezone. May be absent. |
| `disconnection_reason` | Maps outbound voicemail/no-answer/busy/failure into offer outcomes when no explicit decision exists. |
| `transcript` | Conversation text displayed on Call transcripts; available when supplied by the webhook. |
| `call_analysis.call_summary`, `call_analysis.in_voicemail` | Stored on `call_analyzed`. |
| `latency` | Provider timing object, written to the event log and exposed by `/api/latency`; availability depends on the payload. |

## Event handling

- Configure the agent webhook as `POST /webhooks/retell`, with `call_started`, `call_ended` and `call_analyzed`.
- Requests use `{"event": "...", "call": {...}}`; successful acknowledgement is HTTP 204.
- Duplicate event/call-ID pairs are ignored. Ended outbound calls advance the offer loop only if the call-off remains open.
- `recorded_at` is the application's first observed time. If provider timestamps are missing, the UI labels this **Recorded**, not an invented call start time.
- `/api/state` exposes calls and ranked call-offs; `/api/latency` exposes function events and ended-call timing events.
- Backend function durations exclude phone audio, network ingress, Retell processing and background dialing. Retell latency is a separate measurement.

## Retell call-list and transcript retrieval

The Call transcripts page has an explicit **Sync Retell transcripts** button. It calls `POST /api/calls/sync`, not the ranker. Call-offs still come from `log_call_off` and `/api/state`.

- Provider API: [`POST /v3/list-calls`](https://docs.retellai.com/api-references/list-calls) returns a paginated `items` list but **omits transcripts and recording URLs**. Full records use `GET /v2/get-call/{call_id}`, matching the installed Retell SDK and verified against this account on December 30. The [Get Call documentation](https://docs.retellai.com/api-references/get-call) currently advertises v1, which returned 404 during live setup; v2 returned 200.
- Sync filters the list to IDs already known from local verification, offers, or webhook call records. It does not import unrelated account calls or invent call-offs.
- Default batch: 20 most recently inserted known IDs; `?limit=50` allows up to 50. `remaining_local`, `not_returned` and `has_more` explicitly report incomplete coverage. This is a bounded demo sync, not a complete account-history crawler.
- Retrieved text, timestamps and analysis enrich persisted display records only. No webhook is replayed; offers, bookings and duplicate-event keys are untouched.
- Provider I/O never runs in a mid-call function or the automatic three-second dashboard refresh. Missing API key returns 503; provider/network/malformed-response failures return 502 and are logged. A failed batch is not partially persisted. Existing text is preserved when Retell has not produced a transcript yet.
- Sync accepts only direct loopback requests and rejects proxy-forwarded requests (403). Other existing dashboard APIs still need deployment-level protection; do not expose unauthenticated administrative APIs publicly. Keep provider keys server-side and sanitize recordings/transcripts before sharing.

## Posting per-function latency

After the witnessed calls, run:

```sh
python scripts/latency_report.py --log data/state/call_events.jsonl \
  --call-id CALL_ID_FROM_RETELL --output live-latency.md
```

Repeat `--call-id` to include several witnessed calls. The report includes sample counts, nearest-rank p50/p95, maximum latency and measurement scope. Empty selections fail explicitly. `--bench` is a successful-path local benchmark, labeled **NOT live-call evidence**; it cannot be combined with witnessed call IDs. Do not post benchmark numbers as live results.

## Evidence for the Day 2 group call

Keep the dashboard open on Call-offs before dialing. Record the Retell call ID, call-end time and first visible call-off time. Confirm the record includes the correct shift, loaded-roster candidates and readable reasons. The difference must be at most five seconds.

Run the three attacks in [TEST_UTTERANCES.md](TEST_UTTERANCES.md). Record actual outcomes in [live_test_log.csv](../testing/live_test_log.csv), including the Retell call ID. Do not replace the placeholder with invented passes. Share a sanitized payload/recording: transcripts can contain spoken PINs and OTPs, and phone numbers need redaction.

## Local integration evidence

On 2026-12-29, an isolated FastAPI backend and the actual Streamlit dashboard ran on one machine with a temporary copy of the synthetic roster/schedule and a fake dialer. The browser submitted verification, shift lookup, call-off logging and a `call_ended` webhook. Without manual reload, the call-off became visible **306 ms** after webhook submission.

Read-back confirmed Noor Haddad (`S013`) ranked first, with the reason: "CNA; knows Memory Care; 40h rest since last shift; 16 of 48h this week, no OT; 0 extra shifts in 14 days". The browser displayed the persisted inbound transcript. Three function timing events and one ended-call event were recorded.

This is one local synthetic measurement, not a guarantee for all calls. It excludes the real handset, Retell voice/LLM behavior, provider-to-backend webhook delivery delay and public tunnel. The three live agent attacks, team sign-off and witnessed phone-to-dashboard measurement remain required.

Reproducible automated checks:

```sh
.venv/bin/python -m pytest tests/test_contracts.py tests/test_dashboard.py tests/test_latency.py -q
```
