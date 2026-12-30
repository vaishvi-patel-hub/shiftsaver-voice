# Data Model: Schedule and Roster Display

**Feature**: [spec.md](./spec.md)

## Conventions

- The dashboard reads CoverageCase and Shift data through the backend API and from local JSON files (shifts.json, staff.json).
- Timestamps and dates are displayed in the configured timezone.
- Shift date-range filtering is based on absolute dates derived from the `day` offset field.
- Staff ID in shifts.json (`assigned_staff_id`) maps to staff.json (`id`) to resolve caretaker names.
- Dashboard data is read-only. Focus is on display and data connections; editing is not supported in this version.

## Entity Relationships

```text
Staff (staff.json) 1 ─── * Shift (shifts.json)
     │                           │
     └── id ◄─── assigned_staff_id
```

Each Shift references exactly one Staff member (or none, if unassigned).  
Each Staff member may have zero or more assigned Shifts.

## Shift (source: shifts.json)

The dashboard displays Shift data from shifts.json without modification.

| Field | Constraints and usage |
|---|---|
| `id` | Stable nonblank unique identifier (SH001, SH002, etc.). Included in both Schedule and Roster views. |
| `day` | Relative day offset (0 = today, -1 = yesterday, 1 = tomorrow). Used to derive absolute date for display. |
| `start` | Shift start time in HH:MM format (24-hour). Included in both views. |
| `end` | Shift end time in HH:MM format (24-hour). Included in both views. Duration is calculated as end - start. |
| `unit` | Care unit or department (Memory Care, Skilled Nursing, Assisted Living, etc.). Included in both views. |
| `role` | Staff role required (CNA, LPN, etc.). Included in both views. |
| `required_certifications` | Array of required certifications. Shown in Schedule View on demand (hover/details). |
| `acuity` | Acuity level (1-3). Shown in Schedule View on demand (hover/details); may inform roster filtering in future. |
| `assigned_staff_id` | Staff ID of assigned caretaker (links to staff.json `id`), or null/missing if unassigned. Used to look up caretaker name. |

## Staff (source: staff.json)

The dashboard displays Staff data from staff.json without modification or enrollment.

| Field | Constraints and usage |
|---|---|
| `id` | Stable nonblank unique identifier (S001, S002, etc.). Displayed in Caretaker Roster. |
| `first_name` | Caretaker first name. Combined with last_name for full display name. |
| `last_name` | Caretaker last name. Combined with first_name for full display name. |
| `role` | Staff role (CNA, LPN, etc.). Displayed in Caretaker Roster. |
| `certifications` | Array of held certifications. Shown in Caretaker Roster detail view on demand. |
| `units` | Array of authorized units. May inform future filtering or assignment logic. |
| `acuity_level` | Maximum acuity the staff can handle (1-3). Shown in detail view on demand. |
| `desired_weekly_hours` | Preferred weekly hours; used for informational display (future). |
| `max_weekly_hours` | Maximum weekly hours allowed; used for future workload analysis. |
| `hourly_rate` | Pay rate; never displayed in dashboard. |
| `status` | Employment status (active, inactive). Only active staff appear in Caretaker Roster; inactive staff may appear in Schedule View as historical context. |
| `unavailable_days` | List of day offsets when staff is unavailable; used for future conflict detection. |
| `pickup_days` | List of day offsets for extra shifts picked up; used for future workload fairness analysis. |
| `employee_id` | HR employee ID; shown in Caretaker Roster if relevant. |
| `phone` | Contact phone; never displayed in dashboard (sensitive). |
| `date_of_birth` | DOB; never displayed in dashboard (sensitive). |
| `pin_hash` | Verification credential; never displayed in dashboard (sensitive). |

## Dashboard Display Models

### DisplayShift

Derived from shifts.json with resolved staff reference:

| Field | Source and derivation |
|---|---|
| `id` | shifts.json.id |
| `absolute_date` | Derived from shifts.json.day: today + day offset; converted to YYYY-MM-DD. |
| `day_name` | Derived from absolute_date (Mon, Tue, Wed, etc.). |
| `start_time` | shifts.json.start (HH:MM, 24-hour). |
| `end_time` | shifts.json.end (HH:MM, 24-hour). |
| `duration_hours` | Calculated: (end_time - start_time) in hours; handles overnight shifts (e.g., 23:00-07:00 = 8h). |
| `unit` | shifts.json.unit. |
| `role` | shifts.json.role. |
| `required_certifications` | shifts.json.required_certifications. |
| `acuity` | shifts.json.acuity. |
| `assigned_staff_id` | shifts.json.assigned_staff_id (null if unassigned). |
| `assigned_caretaker_name` | Resolved from staff.json[assigned_staff_id].first_name + " " + staff.json[assigned_staff_id].last_name; "Unassigned" if null; "Unknown (ID: SXXX)" if ID not found. |
| `status` | "Assigned" or "Unassigned" (derived from assigned_staff_id). |

### DisplayCaretaker

Derived from staff.json with resolved shift assignments:

| Field | Source and derivation |
|---|---|
| `id` | staff.json.id. |
| `full_name` | staff.json.first_name + " " + staff.json.last_name. |
| `role` | staff.json.role. |
| `certifications` | staff.json.certifications. |
| `authorized_units` | staff.json.units. |
| `status` | staff.json.status (active, inactive). |
| `assigned_shifts` | List of DisplayShift records where assigned_staff_id == id, sorted by absolute_date and start_time. |
| `total_hours_selected_period` | Calculated sum of duration_hours for all assigned_shifts within the selected date range. |

## Projection and Consistency Rules

### Schedule View Projections

- Build the shift list from shifts.json and resolve each assigned_staff_id to caretaker name via staff.json lookup.
- Display all shifts, including unassigned ones.
- Group shifts by absolute date (derived from day offset).
- Sort shifts within each date by start_time.
- Unassigned shifts are marked clearly and displayed alongside assigned shifts.
- Filters apply to in-memory lists of DisplayShift records; original JSON data is not modified.
- If assigned_staff_id refers to nonexistent staff, flag as data error; display as "Unknown Staff (ID: SXXX)" for transparency.
- Inactive staff may appear in historical shifts (past dates) with an "(Inactive)" label; do not include in current/future Schedule View once filtering is implemented.

### Caretaker Roster Projections

- Build the caretaker list from staff.json, filtering to status == "active".
- For each caretaker, resolve their assigned shifts by filtering shifts.json where assigned_staff_id == caretaker.id.
- Group shifts by absolute date and sort by start_time within each date.
- Calculate total_hours_selected_period as the sum of shift durations within the selected date range (default: current week).
- Caretakers with no assigned shifts in the selected period display 0 hours and "No assigned shifts for this period".

### Data Consistency

- Both views query the same shifts.json and staff.json; no separate schedule or roster files are maintained.
- When shifts.json or staff.json is reloaded (via Refresh button or app reload), both views reflect the latest data.
- Cross-references (assigned_staff_id -> staff.json.id) are validated; mismatches are reported without crashing.
- Staff names are resolved at display time, not stored; updates to staff.json.first_name or staff.json.last_name are reflected on next view refresh.

## Data Quality & Validation

### Required Fields

- shifts.json.id, day, start, end, unit, role, assigned_staff_id (may be null)
- staff.json.id, first_name, last_name, status

### Edge Cases and Handling

| Edge Case | Handling |
|---|---|
| assigned_staff_id is null | Display shift as "Unassigned"; no error. |
| assigned_staff_id refers to nonexistent staff | Display "Unknown Staff (ID: SXXX)"; log data inconsistency. |
| Overnight shift (end before start) | Treat as spanning midnight; duration is 24 - (start - end) hours; e.g., 23:00-07:00 = 8h. |
| Inactive staff with assigned shifts | Included in Schedule View as historical record (past dates only); not included in Caretaker Roster. |
| Caretaker with no shifts | Appears in Caretaker Roster with 0 hours; "No assigned shifts for this period". |
| Empty shifts.json or staff.json | Display appropriate empty state without crashing. |
| Date parsing error (invalid day offset) | Log error; display shift with "Unknown Date". |

## Privacy and Security

- Never display: phone numbers, email addresses, PIN hashes, date of birth, hourly_rate, verification credentials.
- Display only: id, full_name, role, certifications (if necessary for assignment context), authorized_units (if necessary).
- All data is read-only in the dashboard; no mutating operations are exposed.

## Caching and Refresh

- Load shifts.json and staff.json once at app startup and cache in memory.
- Provide a "Refresh Data" button to reload both files from disk (useful for manual testing or external updates).
- Streamlit's `@st.cache_data` decorator is recommended for efficient reloading.
