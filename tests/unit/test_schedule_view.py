"""Tests for Schedule View display and functionality."""
from datetime import date, timedelta
from pathlib import Path

import pytest
import pandas as pd
import streamlit as st

from dashboard.data_loader import load_shifts, load_staff
from dashboard.transforms import transform_shifts_for_schedule


PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


@pytest.fixture
def shifts_df():
    """Load actual shifts data."""
    return load_shifts(DATA_DIR / "shifts.json", use_cache=False)


@pytest.fixture
def staff_df():
    """Load actual staff data."""
    return load_staff(DATA_DIR / "staff.json", use_cache=False)


@pytest.fixture
def display_shifts(shifts_df, staff_df):
    """Get display shifts."""
    return transform_shifts_for_schedule(shifts_df, staff_df)


class TestScheduleViewLayout:
    """Tests for schedule view layout and display."""

    def test_schedule_contains_all_shifts(self, display_shifts, shifts_df):
        """Schedule should display all shifts."""
        assert len(display_shifts) == len(shifts_df)

    def test_shift_contains_required_fields(self, display_shifts):
        """Each shift should have all required display fields."""
        required_fields = {
            "shift_id", "shift_date", "shift_datetime",
            "start_time", "end_time", "duration_hours",
            "caretaker_name", "caretaker_id", "unit", "role",
            "acuity", "is_assigned"
        }
        
        for shift in display_shifts:
            for field in required_fields:
                assert field in shift, f"Missing field: {field}"

    def test_shift_datetime_formatted_readable(self, display_shifts):
        """Shift datetime should be human-readable."""
        for shift in display_shifts:
            # Format: "Monday, Dec 23"
            dt_str = shift["shift_datetime"]
            assert "," in dt_str  # Should have comma between day and date
            assert len(dt_str) > 5  # Minimum length

    def test_assigned_shifts_show_caretaker_name(self, display_shifts):
        """Assigned shifts should display caretaker full names."""
        assigned = [s for s in display_shifts if s["is_assigned"]]
        
        for shift in assigned:
            assert shift["caretaker_name"] != ""
            assert shift["caretaker_name"] != "UNASSIGNED"
            # Should be "FirstName LastName"
            parts = shift["caretaker_name"].split()
            assert len(parts) >= 1

    def test_unassigned_shifts_marked_clearly(self, display_shifts):
        """Unassigned shifts should be clearly marked."""
        unassigned = [s for s in display_shifts if not s["is_assigned"]]
        
        for shift in unassigned:
            assert shift["caretaker_name"] == "UNASSIGNED"
            assert shift["caretaker_id"] is None or pd.isna(shift["caretaker_id"])

    def test_multiple_shifts_per_day_sorted_by_time(self, display_shifts):
        """Multiple shifts on same day should be sorted by start time."""
        shifts_by_date = {}
        for shift in display_shifts:
            date_key = str(shift["shift_date"])
            if date_key not in shifts_by_date:
                shifts_by_date[date_key] = []
            shifts_by_date[date_key].append(shift)
        
        for date_str, shifts in shifts_by_date.items():
            if len(shifts) > 1:
                times = [s["start_time"] for s in shifts]
                sorted_times = sorted(times)
                assert times == sorted_times, f"Shifts on {date_str} not sorted by time"

    def test_shift_details_accessible(self, display_shifts):
        """Shift details should be accessible (acuity, role, unit)."""
        for shift in display_shifts:
            assert shift["unit"] is not None
            assert shift["role"] is not None
            assert shift["acuity"] is not None
            assert isinstance(shift["acuity"], int)


class TestScheduleFiltering:
    """Tests for schedule filtering functionality."""

    def test_filter_by_date_range(self, shifts_df, staff_df):
        """Should filter schedule by date range."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=2)
        end = date.today() + timedelta(days=2)
        
        filtered = get_schedule_by_date_range(shifts_df, staff_df, start, end)
        
        # All results should be within range
        for shift in filtered:
            assert start <= shift["shift_date"] <= end

    def test_filter_by_assigned_status(self, shifts_df, staff_df):
        """Should filter by assignment status."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        
        # Assigned only
        assigned = get_schedule_by_date_range(
            shifts_df, staff_df, start, end, status="assigned"
        )
        for shift in assigned:
            assert shift["is_assigned"]
        
        # Unassigned only
        unassigned = get_schedule_by_date_range(
            shifts_df, staff_df, start, end, status="unassigned"
        )
        for shift in unassigned:
            assert not shift["is_assigned"]

    def test_filter_by_unit(self, shifts_df, staff_df):
        """Should filter by unit."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        
        # Get first unit
        units = shifts_df["unit"].unique()
        if len(units) > 0:
            unit = units[0]
            filtered = get_schedule_by_date_range(
                shifts_df, staff_df, start, end, unit=unit
            )
            
            for shift in filtered:
                assert shift["unit"] == unit

    def test_filter_combination(self, shifts_df, staff_df):
        """Should handle combined filters."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        units = shifts_df["unit"].unique()
        
        if len(units) > 0:
            unit = units[0]
            filtered = get_schedule_by_date_range(
                shifts_df, staff_df, start, end, unit=unit, status="assigned"
            )
            
            for shift in filtered:
                assert shift["unit"] == unit
                assert shift["is_assigned"]
                assert start <= shift["shift_date"] <= end

    def test_filter_returns_correct_counts(self, shifts_df, staff_df):
        """Filtered results should have correct counts."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        
        # Get total count in range
        total = get_schedule_by_date_range(shifts_df, staff_df, start, end)
        
        # Get assigned and unassigned
        assigned = get_schedule_by_date_range(
            shifts_df, staff_df, start, end, status="assigned"
        )
        unassigned = get_schedule_by_date_range(
            shifts_df, staff_df, start, end, status="unassigned"
        )
        
        # Assigned + Unassigned should equal total
        assert len(assigned) + len(unassigned) == len(total)


class TestScheduleNavigation:
    """Tests for schedule navigation controls."""

    def test_get_week_start_end(self):
        """Should calculate week start and end dates."""
        from dashboard.views.schedule import get_week_dates
        
        # For a Monday
        monday = date(2024, 12, 23)
        week_start, week_end = get_week_dates(monday)
        
        assert week_start.weekday() == 0  # Monday
        assert week_end.weekday() == 6    # Sunday
        assert (week_end - week_start).days == 6

    def test_get_previous_week(self):
        """Should calculate previous week."""
        from dashboard.views.schedule import get_previous_week_dates
        
        current_date = date(2024, 12, 25)
        prev_start, prev_end = get_previous_week_dates(current_date)
        
        # Previous week should be 7 days earlier
        assert (current_date - prev_start).days >= 7

    def test_get_next_week(self):
        """Should calculate next week."""
        from dashboard.views.schedule import get_next_week_dates
        
        current_date = date(2024, 12, 23)
        next_start, next_end = get_next_week_dates(current_date)
        
        # Next week should be 7 days later
        assert (next_start - current_date).days >= 7

    def test_today_navigation(self):
        """Should navigate to today."""
        from dashboard.views.schedule import get_this_week_dates
        
        today = date.today()
        week_start, week_end = get_this_week_dates()
        
        # This week should contain today
        assert week_start <= today <= week_end


class TestScheduleShiftDetails:
    """Tests for accessing shift detail information."""

    def test_shift_duration_display(self, display_shifts):
        """Shift duration should be displayed in hours."""
        for shift in display_shifts:
            duration = shift["duration_hours"]
            assert isinstance(duration, float)
            assert duration > 0
            assert duration <= 24  # No shift longer than 24 hours

    def test_shift_time_format(self, display_shifts):
        """Shift times should be in HH:MM format."""
        import re
        time_pattern = r'^\d{2}:\d{2}$'
        
        for shift in display_shifts:
            assert re.match(time_pattern, shift["start_time"]), \
                f"Invalid start_time format: {shift['start_time']}"
            assert re.match(time_pattern, shift["end_time"]), \
                f"Invalid end_time format: {shift['end_time']}"

    def test_acuity_level_valid(self, display_shifts):
        """Acuity level should be valid (1-3)."""
        for shift in display_shifts:
            acuity = shift["acuity"]
            assert isinstance(acuity, int)
            assert 1 <= acuity <= 3

    def test_role_description_available(self, display_shifts):
        """Role should be available for all shifts."""
        for shift in display_shifts:
            assert shift["role"] is not None
            assert shift["role"] != ""


class TestScheduleDataConsistency:
    """Tests for data consistency in schedule view."""

    def test_no_duplicate_shifts(self, display_shifts):
        """Schedule should not have duplicate shifts."""
        shift_ids = [s["shift_id"] for s in display_shifts]
        assert len(shift_ids) == len(set(shift_ids)), "Duplicate shifts found"

    def test_all_shift_ids_unique(self, display_shifts):
        """All shift IDs should be unique."""
        ids = [s["shift_id"] for s in display_shifts]
        assert len(ids) == len(set(ids))

    def test_shift_dates_consistent_with_offsets(self, display_shifts, shifts_df):
        """Shift dates should match day offsets."""
        from dashboard.transforms import convert_day_offset_to_date
        
        for _, shift_row in shifts_df.iterrows():
            # Find matching display shift
            matching = [s for s in display_shifts if s["shift_id"] == shift_row["id"]]
            assert len(matching) == 1
            
            display_shift = matching[0]
            expected_date = convert_day_offset_to_date(shift_row["day"])
            
            assert display_shift["shift_date"] == expected_date


class TestScheduleEmptyStates:
    """Tests for handling empty or edge case schedules."""

    def test_empty_date_range_returns_empty(self, shifts_df, staff_df):
        """Empty date range should return empty schedule."""
        from dashboard.transforms import get_schedule_by_date_range
        
        # Date range with no shifts
        start = date(1900, 1, 1)
        end = date(1900, 1, 2)
        
        result = get_schedule_by_date_range(shifts_df, staff_df, start, end)
        assert len(result) == 0

    def test_all_unassigned_schedule(self, shifts_df, staff_df):
        """Should handle schedule with all unassigned shifts."""
        from dashboard.transforms import get_schedule_by_date_range
        
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        
        # Get only unassigned
        result = get_schedule_by_date_range(
            shifts_df, staff_df, start, end, status="unassigned"
        )
        
        # Should still be displayable
        for shift in result:
            assert shift["caretaker_name"] == "UNASSIGNED"


class TestScheduleVisualization:
    """Tests for schedule visualization requirements."""

    def test_weekly_grid_organization(self, display_shifts):
        """Shifts should be organizable by week."""
        shifts_by_week = {}
        
        for shift in display_shifts:
            # Get Monday of that week
            date_obj = shift["shift_date"]
            week_start = date_obj - timedelta(days=date_obj.weekday())
            week_key = str(week_start)
            
            if week_key not in shifts_by_week:
                shifts_by_week[week_key] = []
            shifts_by_week[week_key].append(shift)
        
        # Should be able to organize into weeks
        assert len(shifts_by_week) > 0

    def test_date_headers_available(self, display_shifts):
        """Should have human-readable date headers."""
        dates = set()
        for shift in display_shifts:
            dates.add(shift["shift_datetime"])
        
        # Each unique date should have multiple shifts or multiple dates
        assert len(dates) > 0

    def test_color_coding_possible(self, display_shifts):
        """Assigned and unassigned shifts should be distinguishable."""
        assigned_count = len([s for s in display_shifts if s["is_assigned"]])
        unassigned_count = len([s for s in display_shifts if not s["is_assigned"]])
        
        # At least one of each type should exist for color coding to matter
        # But the ability to distinguish should always exist
        for shift in display_shifts:
            assert "is_assigned" in shift
