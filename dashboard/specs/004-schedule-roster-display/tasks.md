# Tasks: Schedule and Roster Display

**Input**: Design documents from `specs/004-schedule-roster-display/`

**Prerequisites**: `spec.md`, `data-model.md`

**Tests**: Required by the project constitution and feature success criteria. Write focused tests before implementation and verify they fail for the missing behavior.

## Phase 1: Setup and Data Loading

**Purpose**: Set up module structure and implement basic data loading and transformation.

- [ ] T001 [P] Create dashboard schedule/roster modules under `dashboard/views/` and test files under `tests/{unit,integration}/`.
- [ ] T002 [P] Write data loading tests in `tests/unit/test_schedule_data_loading.py` for:
  - Loading shifts.json and staff.json
  - Validating required fields
  - Handling missing or malformed JSON
  - Caching and refresh behavior
- [ ] T003 [P] Write data transformation tests in `tests/unit/test_shift_staff_resolution.py` for:
  - Converting relative day offsets to absolute dates
  - Resolving assigned_staff_id to caretaker names
  - Handling unassigned shifts
  - Detecting nonexistent staff references
  - Calculating shift duration (including overnight shifts)
- [ ] T004 Implement data loading utilities in `dashboard/data_loader.py`:
  - Load shifts.json and staff.json
  - Parse JSON safely
  - Return Pandas DataFrames or equivalent structures
  - Implement Streamlit caching with refresh capability
- [ ] T005 Implement data transformation in `dashboard/transforms.py`:
  - Convert shifts to DisplayShift records
  - Resolve staff assignments
  - Calculate dates and durations
  - Handle edge cases and data errors

**Checkpoint**: Data loads, transforms, and resolves correctly; all required fields and edge cases are handled.

---

## Phase 2: Schedule View

**Purpose**: Implement the weekly schedule display with filtering.

- [ ] T006 [P] Write Schedule View layout tests in `tests/unit/test_schedule_view.py` for:
  - All shifts appear organized by date and time
  - Assigned shifts show caretaker name, unit, role
  - Unassigned shifts are visually distinct and clearly labeled
  - Multiple shifts per day are sorted by start time
  - Shift details (acuity, certifications) are accessible
- [ ] T007 [P] Write Schedule View filter tests in `tests/unit/test_schedule_filters.py` for:
  - Date filter (single date, range, week)
  - Status filter (Assigned/Unassigned)
  - Unit filter
  - Filter combination logic
  - Accurate result counts
- [ ] T008 [P] Write integration test in `tests/integration/test_schedule_integration.py` for:
  - Load all shifts, resolve staff, verify display accuracy
  - Date offset conversion correctness
  - No sensitive data exposure
  - Empty dataset handling
- [ ] T009 Implement Schedule View in `dashboard/views/schedule.py`:
  - Load and cache shifts/staff data
  - Implement filter controls (date range, status, unit, etc.)
  - Display shifts organized by date and time
  - Show caretaker names, unit, role for assigned shifts
  - Mark unassigned shifts clearly
  - Provide details view (hover/expandable) for acuity and certifications
  - Navigation buttons (◀ Week ▶, Today)
  - Refresh button for data reload

**Checkpoint**: Schedule View displays all shifts correctly with filtering, no sensitive data exposed.

---

## Phase 3: Caretaker Roster View

**Purpose**: Implement the roster display with caretaker-centric view and hour calculations.

- [ ] T010 [P] Write Caretaker Roster layout tests in `tests/unit/test_roster_view.py` for:
  - All active staff appear with ID and full name
  - Each caretaker's shifts appear organized by date
  - Shift details (time, unit, role, duration) are correct
  - Inactive staff do not appear
  - Caretakers with no shifts show "No shifts" message
- [ ] T011 [P] Write Roster hour calculation tests in `tests/unit/test_roster_hours.py` for:
  - Total hours calculated correctly for selected date range
  - Overnight shifts included in calculations
  - Multiple shifts per day summed correctly
  - Date range filter applied correctly
- [ ] T012 [P] Write Roster filter tests in `tests/unit/test_roster_filters.py` for:
  - Filter by individual caretaker
  - Filter by date range
  - Filter by unit
  - Combined filters work correctly
- [ ] T013 [P] Write Roster integration test in `tests/integration/test_roster_integration.py` for:
  - Load all staff and shifts, verify consistency with Schedule View
  - Inactive staff excluded; active staff included
  - Shift counts and hour totals accurate
  - Cross-reference with Schedule View: same shift data
- [ ] T014 Implement Caretaker Roster View in `dashboard/views/roster.py`:
  - Load and cache shifts/staff data
  - Filter to active staff only
  - Display caretaker list with ID, name, role
  - Show expandable shifts organized by date
  - Each shift shows: date, start-end time, duration, unit, role
  - Calculate and display total hours for selected period
  - Implement filter controls (caretaker, date range, unit)
  - Collapsible/expandable UI for each caretaker

**Checkpoint**: Caretaker Roster displays all active staff with their shifts and correct hour totals; filters work as specified.

---

## Phase 4: Integration and Consistency

**Purpose**: Verify that both views share data consistently and test cross-view behavior.

- [ ] T015 [P] Write schedule-roster consistency tests in `tests/integration/test_schedule_roster_consistency.py`:
  - Same shift appears identically in both views
  - Updates to shifts.json are reflected in both views on refresh
  - Staff name resolution is identical in both views
  - Unassigned shifts appear in Schedule; not in Roster
  - Inactive staff not in Roster; may appear in Schedule (past context)
- [ ] T016 [P] Write data integrity tests in `tests/integration/test_data_integrity.py`:
  - No duplicate shifts
  - No duplicate staff in Roster (active only)
  - Shift-staff cross-references valid
  - Shift counts in Roster sum to Schedule total
- [ ] T017 Integrate Schedule and Roster views into dashboard app:
  - Add navigation/tabs to switch between Schedule and Roster
  - Ensure data refresh applies to both views
  - Test view switching and data consistency
  - Add "Refresh Data" button at top level
  - Display data source citation (shifts.json, staff.json)

**Checkpoint**: Both views are integrated, stay synchronized, and share a single data source.

---

## Phase 5: Polish and Validation

**Purpose**: Final UI refinements, accessibility, and comprehensive testing.

- [ ] T018 [P] Write end-to-end tests in `tests/e2e/test_schedule_roster_e2e.py`:
  - Load full dataset, navigate views, apply filters
  - Verify all displays are correct and consistent
  - Test view switching and data refresh
- [ ] T019 [P] Write security/privacy tests in `tests/unit/test_schedule_roster_privacy.py`:
  - No phone numbers, email, PIN hash, DOB, hourly_rate in display
  - Verify redaction at all display points
- [ ] T020 [P] Write edge case tests in `tests/unit/test_schedule_roster_edge_cases.py`:
  - Overnight shifts (23:00-07:00)
  - Unassigned shifts
  - Inactive staff with historical shifts
  - Nonexistent staff references
  - Empty datasets
  - Missing required fields
- [ ] T021 Optimize UI/UX based on user feedback:
  - Improve visual hierarchy and readability
  - Ensure all filters are intuitive
  - Add tooltips or help text as needed
  - Verify color coding and visual indicators work for color-blind users
- [ ] T022 Add documentation:
  - User guide for Schedule and Roster views
  - Filter and navigation instructions
  - Assumptions and known limitations
- [ ] T023 Run full test suite:
  - Verify all tests pass
  - Measure code coverage (target: >80% for data layer, >70% for UI)
  - Fix any remaining issues
- [ ] T024 Prepare demo:
  - Create synthetic data or use existing shifts.json and staff.json
  - Walk through Schedule View with filters
  - Walk through Caretaker Roster with hour calculations
  - Demonstrate data consistency between views
  - Show refresh behavior
  - Document any limitations or known issues

**Checkpoint**: UI is polished, all tests pass, documentation is complete, demo is ready.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Independent; must complete before other phases.
- **Schedule View (Phase 2)**: Depends on Setup.
- **Caretaker Roster (Phase 3)**: Depends on Setup; can proceed in parallel with Schedule View or sequentially.
- **Integration (Phase 4)**: Depends on Phases 2 and 3.
- **Polish (Phase 5)**: Depends on Phases 2, 3, and 4.

### Recommended Sequence

1. Complete Phase 1 (Setup and Data Loading).
2. Complete Phase 2 (Schedule View) independently.
3. Complete Phase 3 (Caretaker Roster) independently or in parallel with Phase 2.
4. Complete Phase 4 (Integration) once both views are ready.
5. Complete Phase 5 (Polish) last.

### Within Each Phase

- Write tests first; run and verify they fail for the missing behavior.
- Implement the feature.
- Run tests; verify they pass.
- Refine UI/UX based on test results and user feedback.

---

## Testing Strategy

- **Unit Tests**: Data loading, transformation, filtering, hour calculations, privacy redaction.
- **Integration Tests**: Data consistency, cross-view verification, full workflow with both JSON files.
- **UI Tests**: Layout, filters, navigation, data display accuracy.
- **Edge Case Tests**: Overnight shifts, unassigned shifts, inactive staff, missing data, nonexistent references.
- **E2E Tests**: Full user workflow: load app → view Schedule → apply filters → switch to Roster → refresh data → verify consistency.

---

## Implementation Strategy

### MVP First

1. Load shifts.json and staff.json reliably.
2. Transform and resolve data into DisplayShift and DisplayCaretaker models.
3. Implement Schedule View with basic filtering (date range, status).
4. Implement Caretaker Roster View with caretaker selection and date range.
5. Verify both views use the same underlying data.
6. Test thoroughly for correctness and data consistency.
7. Polish UI and add documentation.

### Notes

- `[P]` marks work in separate files with no unmet prerequisites; can be parallelized.
- Do not parallelize tasks that edit the same shared source file (e.g., `dashboard/app.py`).
- Streamlit's `@st.cache_data` decorator recommended for efficient data loading and refresh.
- Use Pandas DataFrames for data transformation and filtering.
- Keep data layer (loading, transformation, resolution) separate from UI layer (Streamlit views).
- Both views are read-only; focus on accurate display and data connections.
- Synthetic data in shifts.json and staff.json is used for all development and testing until production data is authorized.
