"""Unit tests for shift and staff data transformation.

Tests verify:
- Converting relative day offsets to absolute dates
- Resolving assigned_staff_id to caretaker names
- Handling unassigned shifts
- Detecting nonexistent staff references
- Calculating shift duration (including overnight shifts)
"""
from datetime import date, timedelta

import pandas as pd
import pytest

from dashboard.transforms import (
    convert_day_offset_to_date,
    calculate_shift_duration,
    resolve_staff_name,
    create_display_shift,
    create_display_caretaker,
    transform_shifts_for_schedule,
    transform_staff_for_roster,
    get_caretaker_hours
)


class TestConvertDayOffsetToDate:
    """Tests for converting relative day offsets to absolute dates."""

    def test_today_offset_zero(self):
        """Day offset 0 should be today."""
        result = convert_day_offset_to_date(0)
        assert result == date.today()

    def test_yesterday_offset_negative(self):
        """Day offset -1 should be yesterday."""
        result = convert_day_offset_to_date(-1)
        assert result == date.today() - timedelta(days=1)

    def test_tomorrow_offset_positive(self):
        """Day offset +1 should be tomorrow."""
        result = convert_day_offset_to_date(1)
        assert result == date.today() + timedelta(days=1)

    def test_multiple_days_offset(self):
        """Should handle multi-day offsets."""
        result = convert_day_offset_to_date(-5)
        assert result == date.today() - timedelta(days=5)
        
        result = convert_day_offset_to_date(10)
        assert result == date.today() + timedelta(days=10)

    def test_reference_date(self):
        """Should handle custom reference date."""
        ref_date = date(2024, 12, 25)
        result = convert_day_offset_to_date(0, ref_date)
        assert result == ref_date

    def test_reference_date_with_offset(self):
        """Should apply offset to custom reference date."""
        ref_date = date(2024, 12, 25)
        result = convert_day_offset_to_date(1, ref_date)
        assert result == date(2024, 12, 26)


class TestCalculateShiftDuration:
    """Tests for calculating shift duration."""

    def test_simple_duration(self):
        """Should calculate duration for normal shifts."""
        duration = calculate_shift_duration("07:00", "15:00")
        assert duration == 8  # 8 hours

    def test_fractional_duration(self):
        """Should handle fractional hour shifts."""
        duration = calculate_shift_duration("07:00", "11:30")
        assert duration == 4.5  # 4.5 hours

    def test_one_hour_shift(self):
        """Should handle 1-hour shifts."""
        duration = calculate_shift_duration("10:00", "11:00")
        assert duration == 1

    def test_half_hour_shift(self):
        """Should handle 30-minute shifts."""
        duration = calculate_shift_duration("10:00", "10:30")
        assert duration == 0.5

    def test_overnight_shift(self):
        """Should handle overnight shifts (end time < start time)."""
        # 23:00 to 07:00 next day = 8 hours
        duration = calculate_shift_duration("23:00", "07:00")
        assert duration == 8

    def test_overnight_shift_different_duration(self):
        """Should handle overnight shifts with different durations."""
        # 22:00 to 06:00 next day = 8 hours
        duration = calculate_shift_duration("22:00", "06:00")
        assert duration == 8

    def test_long_overnight_shift(self):
        """Should handle long overnight shifts."""
        # 20:00 to 08:00 next day = 12 hours
        duration = calculate_shift_duration("20:00", "08:00")
        assert duration == 12

    def test_exactly_24_hours(self):
        """Should handle 24-hour shifts (same start and end)."""
        duration = calculate_shift_duration("07:00", "07:00")
        assert duration == 24

    def test_12_hour_shift(self):
        """Should handle 12-hour shifts."""
        duration = calculate_shift_duration("07:00", "19:00")
        assert duration == 12


class TestResolveStaffName:
    """Tests for resolving staff ID to full name."""

    @pytest.fixture
    def staff_df(self):
        """Create test staff dataframe."""
        return pd.DataFrame([
            {"id": "S001", "first_name": "Maria", "last_name": "Lopez"},
            {"id": "S002", "first_name": "James", "last_name": "Carter"},
            {"id": "S003", "first_name": "Sarah", "last_name": "Johnson"}
        ])

    def test_resolve_valid_staff_id(self, staff_df):
        """Should resolve valid staff ID to full name."""
        name = resolve_staff_name("S001", staff_df)
        assert name == "Maria Lopez"

    def test_resolve_different_staff_id(self, staff_df):
        """Should resolve different staff IDs."""
        assert resolve_staff_name("S002", staff_df) == "James Carter"
        assert resolve_staff_name("S003", staff_df) == "Sarah Johnson"

    def test_resolve_nonexistent_staff_id(self, staff_df):
        """Should handle nonexistent staff ID gracefully."""
        name = resolve_staff_name("S999", staff_df)
        assert name == "Unknown Staff (ID: S999)"

    def test_resolve_null_staff_id(self, staff_df):
        """Should handle None/null staff ID."""
        name = resolve_staff_name(None, staff_df)
        assert name == "UNASSIGNED"

    def test_resolve_empty_string_staff_id(self, staff_df):
        """Should handle empty string staff ID."""
        name = resolve_staff_name("", staff_df)
        assert name == "UNASSIGNED"


class TestCreateDisplayShift:
    """Tests for creating display shift objects."""

    @pytest.fixture
    def staff_df(self):
        """Create test staff dataframe."""
        return pd.DataFrame([
            {"id": "S001", "first_name": "Maria", "last_name": "Lopez"},
            {"id": "S002", "first_name": "James", "last_name": "Carter"}
        ])

    def test_create_display_shift_assigned(self, staff_df):
        """Should create display shift with caretaker info."""
        shift = {
            "id": "SH001",
            "day": -5,
            "start": "07:00",
            "end": "15:00",
            "unit": "Memory Care",
            "role": "CNA",
            "acuity": 3,
            "assigned_staff_id": "S001"
        }
        display_shift = create_display_shift(shift, staff_df)
        
        assert display_shift["shift_id"] == "SH001"
        assert display_shift["caretaker_name"] == "Maria Lopez"
        assert display_shift["unit"] == "Memory Care"
        assert display_shift["role"] == "CNA"
        assert display_shift["start_time"] == "07:00"
        assert display_shift["end_time"] == "15:00"
        assert display_shift["duration_hours"] == 8

    def test_create_display_shift_unassigned(self, staff_df):
        """Should handle unassigned shifts."""
        shift = {
            "id": "SH002",
            "day": -4,
            "start": "15:00",
            "end": "23:00",
            "unit": "Skilled Nursing",
            "role": "LPN",
            "acuity": 2,
            "assigned_staff_id": None
        }
        display_shift = create_display_shift(shift, staff_df)
        
        assert display_shift["caretaker_name"] == "UNASSIGNED"
        assert display_shift["shift_id"] == "SH002"

    def test_create_display_shift_overnight(self, staff_df):
        """Should handle overnight shifts correctly."""
        shift = {
            "id": "SH003",
            "day": -2,
            "start": "23:00",
            "end": "07:00",
            "unit": "Memory Care",
            "role": "CNA",
            "acuity": 3,
            "assigned_staff_id": "S002"
        }
        display_shift = create_display_shift(shift, staff_df)
        
        assert display_shift["duration_hours"] == 8
        assert display_shift["start_time"] == "23:00"
        assert display_shift["end_time"] == "07:00"

    def test_create_display_shift_includes_shift_date(self, staff_df):
        """Should include absolute shift date."""
        shift = {
            "id": "SH001",
            "day": -5,
            "start": "07:00",
            "end": "15:00",
            "unit": "Memory Care",
            "role": "CNA",
            "acuity": 3,
            "assigned_staff_id": "S001"
        }
        display_shift = create_display_shift(shift, staff_df)
        
        assert "shift_date" in display_shift
        assert isinstance(display_shift["shift_date"], date)


class TestCreateDisplayCaretaker:
    """Tests for creating display caretaker objects."""

    def test_create_display_caretaker_active(self):
        """Should create display caretaker for active staff."""
        staff = {
            "id": "S001",
            "first_name": "Maria",
            "last_name": "Lopez",
            "role": "CNA",
            "status": "active"
        }
        display_caretaker = create_display_caretaker(staff)
        
        assert display_caretaker["staff_id"] == "S001"
        assert display_caretaker["full_name"] == "Maria Lopez"
        assert display_caretaker["role"] == "CNA"
        assert display_caretaker["is_active"] is True

    def test_create_display_caretaker_inactive(self):
        """Should handle inactive staff."""
        staff = {
            "id": "S002",
            "first_name": "James",
            "last_name": "Carter",
            "role": "LPN",
            "status": "inactive"
        }
        display_caretaker = create_display_caretaker(staff)
        
        assert display_caretaker["is_active"] is False

    def test_create_display_caretaker_no_sensitive_data(self):
        """Should not include sensitive fields."""
        staff = {
            "id": "S001",
            "first_name": "Maria",
            "last_name": "Lopez",
            "role": "CNA",
            "status": "active",
            "phone": "+17328812258",
            "date_of_birth": "1981-02-11",
            "pin_hash": "hash123",
            "hourly_rate": 21.0
        }
        display_caretaker = create_display_caretaker(staff)
        
        assert "phone" not in display_caretaker
        assert "date_of_birth" not in display_caretaker
        assert "pin_hash" not in display_caretaker
        assert "hourly_rate" not in display_caretaker


class TestTransformShiftsForSchedule:
    """Tests for transforming shifts for schedule view."""

    @pytest.fixture
    def shifts_df(self):
        """Create test shifts dataframe."""
        return pd.DataFrame([
            {
                "id": "SH001",
                "day": -5,
                "start": "07:00",
                "end": "15:00",
                "unit": "Memory Care",
                "role": "CNA",
                "acuity": 3,
                "assigned_staff_id": "S001"
            },
            {
                "id": "SH002",
                "day": -5,
                "start": "15:00",
                "end": "23:00",
                "unit": "Memory Care",
                "role": "CNA",
                "acuity": 3,
                "assigned_staff_id": None
            }
        ])

    @pytest.fixture
    def staff_df(self):
        """Create test staff dataframe."""
        return pd.DataFrame([
            {"id": "S001", "first_name": "Maria", "last_name": "Lopez"}
        ])

    def test_transform_shifts_for_schedule(self, shifts_df, staff_df):
        """Should transform all shifts correctly."""
        result = transform_shifts_for_schedule(shifts_df, staff_df)
        
        assert len(result) == 2
        assert result[0]["caretaker_name"] == "Maria Lopez"
        assert result[1]["caretaker_name"] == "UNASSIGNED"

    def test_transform_shifts_sorted_by_date_time(self, shifts_df, staff_df):
        """Should return shifts sorted by date and time."""
        # Add shift with different date
        shifts_df.loc[2] = {
            "id": "SH003",
            "day": -4,
            "start": "07:00",
            "end": "15:00",
            "unit": "Memory Care",
            "role": "CNA",
            "acuity": 3,
            "assigned_staff_id": "S001"
        }
        result = transform_shifts_for_schedule(shifts_df, staff_df)
        
        # Should be sorted by date then time
        assert len(result) == 3
        # Earlier date first
        assert result[0]["shift_date"] < result[1]["shift_date"] or result[0]["start_time"] < result[1]["start_time"]


class TestTransformStaffForRoster:
    """Tests for transforming staff for roster view."""

    @pytest.fixture
    def staff_df(self):
        """Create test staff dataframe."""
        return pd.DataFrame([
            {
                "id": "S001",
                "first_name": "Maria",
                "last_name": "Lopez",
                "role": "CNA",
                "status": "active"
            },
            {
                "id": "S002",
                "first_name": "James",
                "last_name": "Carter",
                "role": "LPN",
                "status": "inactive"
            }
        ])

    def test_transform_staff_for_roster(self, staff_df):
        """Should transform all active staff."""
        result = transform_staff_for_roster(staff_df)
        
        # Should only include active staff
        assert len(result) == 1
        assert result[0]["full_name"] == "Maria Lopez"
        assert result[0]["is_active"] is True

    def test_transform_staff_excludes_inactive(self, staff_df):
        """Should exclude inactive staff."""
        result = transform_staff_for_roster(staff_df)
        
        names = [r["full_name"] for r in result]
        assert "James Carter" not in names


class TestGetCaretakerHours:
    """Tests for calculating caretaker hours."""

    @pytest.fixture
    def shifts_df(self):
        """Create test shifts dataframe."""
        return pd.DataFrame([
            {
                "id": "SH001",
                "day": -2,
                "start": "07:00",
                "end": "15:00",
                "assigned_staff_id": "S001"
            },
            {
                "id": "SH002",
                "day": -2,
                "start": "15:00",
                "end": "23:00",
                "assigned_staff_id": "S001"
            },
            {
                "id": "SH003",
                "day": -1,
                "start": "07:00",
                "end": "15:00",
                "assigned_staff_id": "S001"
            },
            {
                "id": "SH004",
                "day": -1,
                "start": "07:00",
                "end": "15:00",
                "assigned_staff_id": "S002"
            }
        ])

    def test_get_caretaker_hours_total(self, shifts_df):
        """Should calculate total hours for caretaker."""
        hours = get_caretaker_hours("S001", shifts_df)
        # 8 + 8 + 8 = 24 hours
        assert hours == 24

    def test_get_caretaker_hours_different_staff(self, shifts_df):
        """Should calculate hours for different staff."""
        hours = get_caretaker_hours("S002", shifts_df)
        # 8 hours
        assert hours == 8

    def test_get_caretaker_hours_unassigned_shifts(self, shifts_df):
        """Should ignore unassigned shifts."""
        shifts_df.loc[4] = {
            "id": "SH005",
            "day": -1,
            "start": "15:00",
            "end": "23:00",
            "assigned_staff_id": None
        }
        hours = get_caretaker_hours("S001", shifts_df)
        # Still 24 hours (unassigned not counted)
        assert hours == 24

    def test_get_caretaker_hours_no_shifts(self, shifts_df):
        """Should return 0 for caretaker with no shifts."""
        hours = get_caretaker_hours("S999", shifts_df)
        assert hours == 0

    def test_get_caretaker_hours_date_range(self, shifts_df):
        """Should calculate hours for specific date range."""
        start_date = date.today() - timedelta(days=1)
        end_date = date.today() - timedelta(days=1)
        hours = get_caretaker_hours("S001", shifts_df, start_date, end_date)
        # S001 has 1 shift on day -1 = 8 hours
        assert hours == 8
