# Feature Specification: Schedule and Roster Display

**Feature Branch**: `004-schedule-roster-display`

**Created**: 2026-12-29

**Status**: Draft

**Input**: User requirements for visual schedule and caretaker roster display using shifts.json and staff.json

## 1. Executive Summary

This feature adds two complementary dashboard views to manage and visualize shift scheduling:

1. **Schedule View**: A calendar-style or weekly layout showing all shifts organized by date and time, with assigned caretaker names and clear identification of unassigned shifts.
2. **Caretaker Roster View**: A consolidated roster showing each caretaker's assigned shifts with detailed scheduling information.

Both views share a single underlying data source (shifts.json and staff.json) to ensure consistency and eliminate duplicate data maintenance.

## 2. User Scenarios & Testing

### User Story 1 - View Weekly Schedule (Priority: P1)

As a staffing coordinator, I want to see all shifts in a weekly calendar layout so I can quickly identify which shifts are covered and which need staff assignments.

**Why this priority**: Supervisors need an at-a-glance view of shift coverage to make immediate staffing decisions.

**Independent Test**: Load all shifts from shifts.json, resolve staff assignments from staff.json, and verify the schedule displays accurately with assigned caretakers and identifies unassigned shifts.

**Acceptance Scenarios**:

1. **Given** shifts exist in shifts.json, **When** the Schedule View loads, **Then** all shifts appear organized by date and time with start/end times clearly displayed.
2. **Given** a shift has an assigned staff ID, **When** the schedule displays, **Then** the caretaker's name appears on the shift; shift includes unit, role, and shift duration.
3. **Given** a shift has no assigned staff ID (null or missing), **When** the schedule displays, **Then** the shift is visually distinct and clearly labeled as "Unassigned".
4. **Given** multiple shifts exist for the same day, **When** the schedule displays, **Then** shifts are organized by start time and shift duration is clear.
5. **Given** the user applies a date filter, **When** the filter is applied, **Then** only shifts within the selected date range appear and the total reflects the filtered results.
6. **Given** the user applies a status filter (Assigned/Unassigned), **When** the filter is applied, **Then** only matching shifts appear.
7. **Given** the backend data updates, **When** the view refreshes, **Then** changes are immediately reflected without requiring a manual reload.

### User Story 2 - View Caretaker Roster (Priority: P1)

As a staffing coordinator, I want to see each caretaker's complete roster of assigned shifts so I can understand their weekly workload and plan coverage.

**Why this priority**: Supervisors need to quickly see which shifts are assigned to each employee to manage workload distribution fairly.

**Independent Test**: Load all staff members from staff.json and their assigned shifts from shifts.json, and verify the roster displays each caretaker with their complete shift list.

**Acceptance Scenarios**:

1. **Given** staff records exist in staff.json, **When** the Caretaker Roster View loads, **Then** all active caretakers appear in a list with their staff IDs and names.
2. **Given** a caretaker has assigned shifts, **When** their roster is displayed, **Then** all shifts appear organized by date with start time, end time, unit, and role clearly shown.
3. **Given** a caretaker has no assigned shifts, **When** their roster is displayed, **Then** it shows a clear message indicating no assigned shifts.
4. **Given** the user filters by caretaker, **When** the filter is applied, **Then** only that caretaker's information and shifts appear.
5. **Given** the user applies a date range filter, **When** the filter is applied, **Then** only shifts within the selected range appear; the total hours for that period are calculated and displayed.
6. **Given** a caretaker's weekly hours are known, **When** their roster displays, **Then** the total hours for the selected period are shown (e.g., "32 hours this week").
7. **Given** the user selects a caretaker's shift from the roster, **When** they click it, **Then** detailed shift information appears (unit, role, acuity, required certifications if any).

### User Story 3 - Schedule and Roster Integration (Priority: P1)

As a system operator, I want both the Schedule and Roster views to automatically stay in sync so that changes in one view are reflected in the other without maintaining separate datasets.

**Why this priority**: Data consistency prevents scheduling errors and ensures supervisors always see accurate information.

**Independent Test**: Verify that shifts.json and staff.json are the single source of truth; both views query and display the same data; no separate schedule or roster files are maintained.

**Acceptance Scenarios**:

1. **Given** a shift is displayed in the Schedule View, **When** that same shift appears in a Caretaker Roster, **Then** both views show identical caretaker name, start time, end time, unit, and role.
2. **Given** a shift is updated (e.g., staff assignment changes), **When** both views refresh, **Then** both display the updated information consistently.
3. **Given** the user navigates between Schedule and Roster views, **When** they return to the previous view, **Then** the data reflects any changes made elsewhere.
4. **Given** multiple shifts share the same caretaker on the same day, **When** both views display them, **Then** they appear together and maintain consistent information.

## 3. Requirements

### Scope Boundaries

**In scope**:

- Display shifts from shifts.json in a visual calendar/weekly schedule format.
- Resolve staff assignments using shifts.json `assigned_staff_id` linked to staff.json.
- Display caretaker names, staff IDs, unit, role, start time, and end time.
- Clearly mark unassigned shifts.
- Provide filters by date, date range, week, shift status (Assigned/Unassigned), and caretaker.
- Display caretaker roster showing all active staff and their assigned shifts.
- Calculate and display total hours per caretaker for a selected period.
- Show shift details on demand (unit, role, acuity, certifications).
- Ensure both views use the same underlying data (no duplicate datasets).
- Support read-only viewing; focus on display and data connections first.

**Out of scope for MVP**:

- Creating, editing, or deleting shifts.
- Reassigning staff to shifts.
- Generating optimal schedules.
- Exporting schedules (future feature).
- Automated conflict detection (future feature).
- Shift swap or trade requests.
- Availability management or time-off requests.
- Real-time synchronization or WebSocket updates.

### Functional Requirements

- **FR-001**: The Schedule View MUST display all shifts from shifts.json organized by date and time in a calendar or weekly grid layout.
- **FR-002**: Each shift MUST display the start time, end time, unit, role, and assigned caretaker name. If no caretaker is assigned, it MUST display "Unassigned".
- **FR-003**: The Caretaker Roster View MUST list all active caretakers (status: "active") from staff.json with their staff ID and full name.
- **FR-004**: Each caretaker's roster MUST show all shifts assigned to them, organized by date, with start time, end time, unit, and role.
- **FR-005**: The Caretaker Roster MUST calculate and display the total hours worked for a selected date range.
- **FR-006**: The Schedule View MUST support filtering by:
  - Single date
  - Date range (week, custom range)
  - Shift status (Assigned or Unassigned)
  - Unit (if applicable)
- **FR-007**: The Caretaker Roster MUST support filtering by:
  - Individual caretaker (dropdown or search)
  - Date range
  - Unit
- **FR-008**: Both views MUST query shifts.json and staff.json as their sole data sources; no separate schedule or roster datasets MUST be maintained.
- **FR-009**: Staff ID in shifts.json `assigned_staff_id` MUST be resolved to caretaker full name using staff.json `id` field.
- **FR-010**: Inactive staff (status: "inactive") MUST NOT appear in the Caretaker Roster; inactive staff MAY appear as historical context in the Schedule View if assigned to past shifts.
- **FR-011**: The Schedule View MUST display shifts in chronological order by date and time (earliest first).
- **FR-012**: The Caretaker Roster MUST display shifts in chronological order by date and time for each caretaker.
- **FR-013**: Both views MUST handle the `day` field in shifts.json (relative day offset; day 0 is today) and convert to absolute dates for display.
- **FR-014**: The views MUST NOT expose unnecessary fields such as PIN hashes, phone numbers, or sensitive employee data.
- **FR-015**: Both views MUST include a data source citation (e.g., "Data from shifts.json and staff.json").

## 4. Data Model

### Source: shifts.json

Each shift record includes:

| Field | Type | Usage |
|---|---|---|
| `id` | string | Unique shift identifier (SH001, SH002, etc.) |
| `day` | integer | Relative day offset (0 = today, -1 = yesterday, 1 = tomorrow) |
| `start` | string | Shift start time (HH:MM format, 24-hour) |
| `end` | string | Shift end time (HH:MM format, 24-hour) |
| `unit` | string | Care unit or department (Memory Care, Skilled Nursing, Assisted Living) |
| `role` | string | Staff role required (CNA, LPN, etc.) |
| `required_certifications` | array | List of certifications required for the shift |
| `acuity` | integer | Acuity level (1-3) |
| `assigned_staff_id` | string or null | Staff ID of assigned caretaker (links to staff.json `id`); null if unassigned |

### Source: staff.json

Each staff record includes:

| Field | Type | Usage |
|---|---|---|
| `id` | string | Unique staff identifier (S001, S002, etc.) |
| `first_name` | string | Caretaker first name |
| `last_name` | string | Caretaker last name |
| `role` | string | Staff role (CNA, LPN, etc.) |
| `certifications` | array | List of certifications held |
| `units` | array | List of units where the staff is authorized to work |
| `acuity_level` | integer | Maximum acuity level the staff can handle (1-3) |
| `desired_weekly_hours` | integer | Preferred weekly hours |
| `max_weekly_hours` | integer | Maximum weekly hours allowed |
| `hourly_rate` | number | Hourly pay rate |
| `status` | string | Employment status (active, inactive) |
| `unavailable_days` | array | List of day offsets when the staff is unavailable |
| `pickup_days` | array | List of day offsets for extra shifts picked up |
| `employee_id` | string | HR employee ID |
| `phone` | string | Contact phone (not for display in dashboard) |
| `date_of_birth` | string | DOB (not for display in dashboard) |
| `pin_hash` | string | Verification credential (not for display in dashboard) |

### Display Model

The views MUST resolve shifts to display:

```
DisplayShift:
  - id (from shifts.json)
  - date (derived from shifts.json.day relative to today)
  - start_time (from shifts.json)
  - end_time (from shifts.json)
  - duration_hours (calculated: end - start)
  - unit (from shifts.json)
  - role (from shifts.json)
  - required_certifications (from shifts.json)
  - acuity (from shifts.json)
  - assigned_caretaker_id (from shifts.json.assigned_staff_id)
  - assigned_caretaker_name (resolved from staff.json[assigned_staff_id])
  - status (Assigned or Unassigned)

DisplayCaretaker:
  - id (from staff.json)
  - full_name (staff.json.first_name + " " + staff.json.last_name)
  - role (from staff.json)
  - certifications (from staff.json)
  - authorized_units (from staff.json.units)
  - status (from staff.json)
  - assigned_shifts (list of DisplayShift where assigned_caretaker_id == id)
  - total_hours_selected_period (calculated sum of DisplayShift.duration_hours)
```

## 5. UI/UX Design Guidelines

### Schedule View Layout

**Weekly Grid Format** (recommended):

```
┌─────────────────────────────────────────────────────────────┐
│ Schedule View                              [◀ Week ▶] [Today]│
├─────────────────────────────────────────────────────────────┤
│ Filters: [Unit ▼] [Status ▼] [Date Range ▼]  [Clear Filters]│
├─────────────────────────────────────────────────────────────┤
│ Mon 12/23  │ Tue 12/24  │ Wed 12/25  │ Thu 12/26  │ Fri 12/27│
├────────────┼────────────┼────────────┼────────────┼────────────┤
│ 07:00-15:00│ 07:00-15:00│ 07:00-15:00│ 07:00-15:00│ 07:00-15:00│
│ Maria Lopez│ Maria Lopez│ James Cart │ Robert Chen│ Priya Patel│
│ Memory Care│ Memory Care│ Memory Care│ Memory Care│ Skilled Nurs│
│ CNA        │ CNA        │ CNA        │ CNA        │ LPN        │
├────────────┼────────────┼────────────┼────────────┼────────────┤
│ 15:00-23:00│ 15:00-23:00│ 15:00-23:00│            │ 15:00-23:00│
│ James Cart │ James Cart │ Robert Chen│ UNASSIGNED │ Robert Chen│
│ Memory Care│ Memory Care│ Memory Care│ Memory Care│ Memory Care│
│ CNA        │ CNA        │ CNA        │ CNA        │ CNA        │
├────────────┼────────────┼────────────┼────────────┼────────────┤
│ 23:00-07:00│ 23:00-07:00│ 23:00-07:00│ 23:00-07:00│            │
│ Maria Lopez│ [Empty]    │ Robert Chen│ James Cart │ UNASSIGNED │
│ Memory Care│            │ Memory Care│ Memory Care│ Memory Care│
│ CNA        │            │ CNA        │ CNA        │ CNA        │
└────────────┴────────────┴────────────┴────────────┴────────────┘

Legend:
  ■ Assigned shift      ■ Unassigned shift
```

**Key UI Elements**:

- Clear date headers with day name and date
- Each time slot shows one shift block
- Shift block includes: caretaker name, unit, role
- Unassigned shifts highlighted with distinct color/style
- Hover shows full details: acuity, certifications, shift ID
- Filter controls at the top (date range, status, unit)
- Navigation arrows to move between weeks
- "Today" button to jump to current week

### Caretaker Roster Layout

**List View with Expandable Details** (recommended):

```
┌─────────────────────────────────────────────────────────────┐
│ Caretaker Roster                        [Date Range ▼]      │
├─────────────────────────────────────────────────────────────┤
│ Filter by Caretaker: [Search or Dropdown ▼]  [Show All]     │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│ Maria Lopez (S001) - CNA - 40 hours this week                │
│ ├─ Mon 12/23: 07:00-15:00 (8h) Memory Care, CNA             │
│ ├─ Tue 12/24: 07:00-15:00 (8h) Memory Care, CNA             │
│ ├─ Wed 12/25: 07:00-15:00 (8h) Memory Care, CNA             │
│ ├─ Thu 12/26: 07:00-15:00 (8h) Memory Care, CNA             │
│ └─ Fri 12/27: 07:00-15:00 (8h) Memory Care, CNA             │
│                                                               │
│ James Carter (S002) - CNA - 24 hours this week               │
│ ├─ Mon 12/23: 15:00-23:00 (8h) Memory Care, CNA             │
│ ├─ Tue 12/24: 15:00-23:00 (8h) Memory Care, CNA             │
│ └─ Wed 12/25: 15:00-23:00 (8h) Memory Care, CNA             │
│                                                               │
│ Aisha Khan (S003) - CNA - 32 hours this week                 │
│ ├─ Mon 12/23: 07:00-15:00 (8h) Memory Care, CNA             │
│ ├─ Tue 12/24: 07:00-15:00 (8h) Memory Care, CNA             │
│ ├─ Wed 12/25: 15:00-23:00 (8h) Assisted Living, CNA         │
│ └─ Thu 12/26: 07:00-15:00 (8h) Memory Care, CNA             │
│                                                               │
│ [Show More Caretakers...]                                    │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

**Key UI Elements**:

- Each caretaker appears as a collapsible section
- Summary shows name, staff ID, role, and total hours for period
- Expandable list of shifts organized by date
- Each shift shows: date, start-end time, duration, unit, role
- Filter to show individual caretaker or all
- Date range selector (default: current week)
- Color-coded or icon indicators for unit type
- Clear indication if caretaker has no assigned shifts

### Visual Indicators

- **Assigned Shifts**: Standard color (e.g., blue)
- **Unassigned Shifts**: Prominent color (e.g., red or yellow) with "UNASSIGNED" label
- **Different Units**: Optional unit-specific icons or subtle color variations
- **Inactive Staff**: Grayed out or marked "(Inactive)" if shown in historical context

## 6. Success Criteria

### Measurable Outcomes

- **SC-001**: 100% of shifts from shifts.json appear in the Schedule View with correct date, time, unit, role, and assigned caretaker name.
- **SC-002**: 100% of active staff from staff.json appear in the Caretaker Roster; inactive staff do not appear.
- **SC-003**: All shifts assigned to a caretaker in the Schedule View also appear in their Caretaker Roster entry; vice versa.
- **SC-004**: Unassigned shifts (assigned_staff_id is null) are clearly marked and visually distinct in both views.
- **SC-005**: Date filters (single date, range, week) correctly limit displayed shifts; count matches filtered results.
- **SC-006**: Total hours calculated for a caretaker's selected period are accurate (sum of shift durations).
- **SC-007**: No sensitive fields (phone, PIN hash, DOB) appear in the UI.
- **SC-008**: Both views query the same shifts.json and staff.json; no separate schedule or roster files exist.
- **SC-009**: Data refresh or view navigation does not introduce inconsistencies between Schedule and Roster views.
- **SC-010**: Shift details (acuity, certifications) are accessible via hover or click without navigating away.

## 7. Assumptions

- The day field in shifts.json uses relative day offsets (0 = today). The UI will convert to absolute dates using the current system date.
- All staff.json entries with status "active" are eligible to appear in the Caretaker Roster.
- Shifts with assigned_staff_id = null are unassigned; no default or fallback assignment is inferred.
- The dataset is small enough (~40 shifts, 12 staff) to load entirely and process in-memory without pagination initially.
- No real-time updates are required for the initial version; a manual refresh is acceptable.
- Shift duration is calculated as end time minus start time (may cross midnight; e.g., 23:00-07:00 is 8 hours).
- The same caretaker may be assigned to multiple shifts on the same day; both appear in their roster.

## 8. Data Quality & Edge Cases

- **Same caretaker, multiple shifts per day**: Both shifts appear in roster and schedule.
- **Overnight shifts (23:00-07:00)**: End time before start time; duration calculated correctly, shift appears on start date.
- **Missing assigned_staff_id**: Treated as unassigned; displayed as "Unassigned".
- **assigned_staff_id refers to nonexistent staff**: Flag as a data error; display as "Unknown Staff (ID: SXXX)" for transparency.
- **Inactive staff still assigned to shifts**: Display shift in Schedule View as a historical record (inactive label); do not include in Caretaker Roster.
- **No shifts for a caretaker in selected period**: Roster shows the caretaker with 0 hours and "No shifts assigned" message.
- **Empty shifts.json or staff.json**: Display appropriate empty state; do not crash.

## 9. Implementation Notes

- Use Streamlit for the UI (consistent with existing dashboard).
- Load shifts.json and staff.json once at app startup; cache in memory or use Streamlit's caching decorator.
- Implement filtering as in-memory queries (Pandas DataFrames recommended).
- Resolve staff assignments using a dictionary lookup (staff_id -> staff record).
- Calculate dates by applying the day offset to `datetime.today()`.
- Display times in 24-hour format consistently.
- Use Streamlit columns and expanders for the weekly grid and roster layout.
- Provide a "Refresh Data" button to reload shifts.json and staff.json if manual updates occur.

## 10. Testing Strategy

- **Unit Tests**: Date conversion, duration calculation, filtering logic, staff resolution.
- **Integration Tests**: Load both JSON files, verify cross-references, test roster-schedule consistency.
- **UI Tests**: Schedule view renders correctly with sample data; roster view shows correct caretaker details and totals.
- **Edge Case Tests**: Overnight shifts, missing staff, inactive employees, empty datasets, unassigned shifts.
- **Data Validation Tests**: No sensitive data exposed; all required fields displayed; filters work correctly.

## 11. Future Enhancements (Out of Scope)

- Drag-and-drop shift assignment.
- Conflict detection (double-booking, insufficient rest).
- Shift swap requests and approvals.
- Export to PDF or CSV.
- Email notifications for schedule changes.
- Mobile-responsive design for phone/tablet.
- Real-time WebSocket updates.
- Advanced analytics (staffing trends, utilization reports).
- Automated scheduling optimization.
