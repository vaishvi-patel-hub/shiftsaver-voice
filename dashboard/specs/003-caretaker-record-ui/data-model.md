# Data Model: Caretaker Record Dashboard

**Feature**: [spec.md](./spec.md)
**Plan**: [plan.md](./plan.md)

## Conventions

- The dashboard reads CoverageCase and CallOff data through the FastAPI service API.
- This feature adds response projections, not duplicate persistent CoverageCase or CallOff entities.
- Timestamps are UTC ISO 8601 instants. Display values use the configured Carecenter timezone.
- CoverageCase date-range filtering is based on `opened_at`.
- Existing employee identity remains `staff_id`. A projection field called `caretaker_id`, if required by an external client, maps to the same `staff_id`.
- Dashboard data is read-only. Source-event and idempotency keys are never returned to the dashboard.

## Entity Relationships

```text
Employee 1 ─── * CoverageCase 0..1 ─── 0..1 CallOff
     │                    │                     │
     └── Shift 1 ─────────┴─────────────────────┘
```

`CallOff.case_id` is unique, so a CoverageCase can have zero or one confirmed CallOff. CoverageCase employee and shift references are nullable until verification/shift confirmation. CallOff employee and shift references are required and refer to the originally assigned employee and shift.

## CoverageCase (source entity)

The dashboard receives CoverageCase data through the API.

| Field | Constraints and projection |
|---|---|
| `case_id` | Stable nonblank primary key; included in case list and details. |
| `source` | `phase1_simulation` or `phase2_retell`; included in case details. |
| `source_event_key` | Required and unique within `source`; not returned by dashboard API. |
| `provider_call_id` | Unique when present; not returned by dashboard API. |
| `staff_id` | Identifier for the originally assigned Employee; may be unavailable before verification; the only employee value displayed is this opaque ID. |
| `shift_id` | Identifier for the originally assigned Shift; may be unavailable before confirmation; included only as approved identifier. |
| `state` | `verifying`, `needs_review`, `searching`, `offering`, `filled`, or `escalated`. |
| `opened_at`, `updated_at` | Required UTC instants; serialized as UTC date-times and rendered in Carecenter timezone. |
| `escalation_reason` | Required in `needs_review` or `escalated`; not returned by dashboard API. The UI receives only an escalation indicator. |

## CallOff (source entity)

The dashboard receives CallOff data through the API.

| Field | Constraints and projection |
|---|---|
| `call_off_id` | Stable nonblank primary key; included in confirmed call-off details. |
| `case_id` | Required unique reference to CoverageCase. |
| `staff_id` | Required reference to the verified employee and originally assigned shift. |
| `shift_id` | Required reference to the shift for which the employee called off. |
| `reason_category` | Optional controlled category; included only if approved for supervisor display. Free-form sensitive detail is not stored. |
| `confirmed_at` | Required UTC instant; rendered in Carecenter timezone. |
| `idempotency_key` | Required unique value; never selected into or returned from dashboard projections. |

## Dashboard API Projections

### CoverageCase summary

Fields returned for list and detail views:

- `case_id`
- `source`
- `staff_id` and `shift_id` when available (nullable)
- `state`
- `opened_at`, `updated_at`
- `has_confirmed_call_off` (derived only by existence of a related CallOff)
- `escalation_required` (derived from `state` being `needs_review` or `escalated`)

Do not return `source_event_key`, `provider_call_id`, or raw `escalation_reason`.
Do not return employee display names or employee codes.

### CallOff summary

Fields returned for a confirmed-absence view:

- `call_off_id`
- `case_id`
- `staff_id`
- `shift_id`
- `reason_category` only where display is approved
- `confirmed_at`

Do not return `idempotency_key`, employee phone number, transcript, or unrelated employee fields.
Do not return employee display names or employee codes.

## Projection and Consistency Rules

- Retrieve the case list from the API and use an optional lookup for related CallOff data; do not exclude cases with no CallOff.
- Retrieve the confirmed-call-off list from the API, joined to its CoverageCase. Do not infer CallOff existence from `CoverageCase.state`.
- A case with no CallOff has `has_confirmed_call_off = false`; it never appears in the confirmed-call-off list.
- Keep each case and CallOff at most once in list output. Existing unique constraints remain authoritative for source-event retries and one CallOff per case.
- If referenced employee or shift data is nullable or unavailable, return null/unavailable and do not substitute another record.
- If linked case, employee, or shift references violate expected identity consistency, do not silently repair them in the read path; surface a safe incomplete-data error and retain the evidence for backend review.
- Select only fields required by dashboard projections. Do not fetch raw phone numbers, source event keys, idempotency keys, transcripts, or free-form escalation text.

