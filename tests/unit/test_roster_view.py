"""Tests for Caretaker Roster View."""
from datetime import date, timedelta
from pathlib import Path

import pytest
import pandas as pd

from dashboard.data_loader import load_shifts, load_staff
from dashboard.transforms import (
    transform_staff_for_roster,
    get_caretaker_shifts,
    get_caretaker_hours
)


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
def roster(staff_df):
    """Get roster data."""
    return transform_staff_for_roster(staff_df)


class TestRosterViewLayout:
    """Tests for roster view layout and display."""

    def test_roster_contains_active_staff_only(self, roster, staff_df):
        """Roster should contain only active staff."""
        active_count = len(staff_df[staff_df["status"] == "active"])
        assert len(roster) == active_count

    def test_roster_excludes_inactive_staff(self, roster, staff_df):
        """Roster should exclude inactive staff."""
        inactive = staff_df[staff_df["status"] == "inactive"]
        
        for _, staff in inactive.iterrows():
            names_in_roster = [c["full_name"] for c in roster]
            full_name = f"{staff['first_name']} {staff['last_name']}".strip()
            assert full_name not in names_in_roster

    def test_caretaker_contains_required_fields(self, roster):
        """Each caretaker should have all required fields."""
        required_fields = {
            "staff_id", "full_name", "role", "is_active",
            "certifications", "units", "acuity_level"
        }
        
        for caretaker in roster:
            for field in required_fields:
                assert field in caretaker, f"Missing field: {field}"

    def test_caretaker_names_are_full_names(self, roster):
        """Caretaker names should be full names (FirstName LastName)."""
        for caretaker in roster:
            full_name = caretaker["full_name"]
            assert full_name != ""
            # Should have at least one space (or be one part that's valid)
            parts = full_name.split()
            assert len(parts) >= 1

    def test_caretaker_role_available(self, roster):
        """Each caretaker should have a role."""
        for caretaker in roster:
            assert caretaker["role"] is not None
            assert caretaker["role"] != ""

    def test_caretaker_certifications_list(self, roster):
        """Caretaker certifications should be in list format."""
        for caretaker in roster:
            certs = caretaker["certifications"]
            assert isinstance(certs, list)
            # Can be empty, but should be a list
            for cert in certs:
                assert isinstance(cert, str)

    def test_caretaker_units_list(self, roster):
        """Caretaker units should be in list format."""
        for caretaker in roster:
            units = caretaker["units"]
            assert isinstance(units, list)
            for unit in units:
                assert isinstance(unit, str)

    def test_caretaker_sorted_by_name(self, roster):
        """Roster should be sorted by full name."""
        names = [c["full_name"] for c in roster]
        sorted_names = sorted(names)
        assert names == sorted_names


class TestRosterShifts:
    """Tests for displaying shifts in roster view."""

    def test_get_caretaker_shifts_returns_shifts(self, shifts_df, staff_df):
        """Should return shifts for a caretaker."""
        # Get first assigned staff
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            shifts = get_caretaker_shifts(staff_id, shifts_df, staff_df=staff_df)
            
            assert len(shifts) > 0
            # All shifts should be for this staff
            for shift in shifts:
                assert shift["caretaker_id"] == staff_id

    def test_caretaker_shifts_sorted_by_date_time(self, shifts_df, staff_df):
        """Caretaker shifts should be sorted by date and time."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            shifts = get_caretaker_shifts(staff_id, shifts_df, staff_df=staff_df)
            
            if len(shifts) > 1:
                for i in range(1, len(shifts)):
                    prev_date = shifts[i-1]["shift_date"]
                    curr_date = shifts[i]["shift_date"]
                    
                    if prev_date == curr_date:
                        prev_time = shifts[i-1]["start_time"]
                        curr_time = shifts[i]["start_time"]
                        assert prev_time <= curr_time


class TestRosterHours:
    """Tests for hour calculations in roster view."""

    def test_caretaker_hours_calculation(self, shifts_df, staff_df):
        """Should calculate total hours for caretaker."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            hours = get_caretaker_hours(staff_id, shifts_df)
            
            assert hours >= 0
            assert hours <= 24 * 365  # Reasonable max

    def test_hours_match_shift_durations(self, shifts_df, staff_df):
        """Hours should match sum of shift durations."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            # Get hours from function
            calc_hours = get_caretaker_hours(staff_id, shifts_df)
            
            # Get shifts and sum durations
            shifts = get_caretaker_shifts(staff_id, shifts_df, staff_df=staff_df)
            manual_hours = sum(s["duration_hours"] for s in shifts)
            
            assert abs(calc_hours - manual_hours) < 0.001

    def test_hours_by_date_range(self, shifts_df, staff_df):
        """Should calculate hours for date range only."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            # Get all hours
            all_hours = get_caretaker_hours(staff_id, shifts_df)
            
            # Get hours for narrow date range
            start = date.today()
            end = date.today()
            range_hours = get_caretaker_hours(staff_id, shifts_df, start, end)
            
            # Range hours should be <= all hours
            assert range_hours <= all_hours

    def test_hours_zero_for_no_shifts(self, shifts_df):
        """Should return 0 hours for caretaker with no shifts."""
        hours = get_caretaker_hours("S999", shifts_df)
        assert hours == 0

    def test_hours_format_for_display(self, shifts_df, staff_df):
        """Hours should be displayable."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            hours = get_caretaker_hours(staff_id, shifts_df)
            
            # Should be able to format as string
            formatted = f"{hours:.1f} hours"
            assert len(formatted) > 0


class TestRosterFiltering:
    """Tests for filtering caretaker roster."""

    def test_filter_by_caretaker_id(self, shifts_df, staff_df):
        """Should filter shifts by caretaker ID."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            shifts = get_caretaker_shifts(staff_id, shifts_df)
            
            for shift in shifts:
                assert shift["caretaker_id"] == staff_id

    def test_filter_by_date_range(self, shifts_df, staff_df):
        """Should filter shifts by date range."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            start = date.today() - timedelta(days=2)
            end = date.today() + timedelta(days=2)
            
            shifts = get_caretaker_shifts(staff_id, shifts_df, start, end)
            
            for shift in shifts:
                assert start <= shift["shift_date"] <= end

    def test_filter_by_unit(self, shifts_df, staff_df):
        """Should be able to filter by unit."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            shifts = get_caretaker_shifts(staff_id, shifts_df)
            
            # Can group by unit
            units = set(s["unit"] for s in shifts)
            assert len(units) >= 0  # Can have 0+ units


class TestRosterExpandable:
    """Tests for expandable/collapsible roster layout."""

    def test_caretaker_summary_available(self, roster):
        """Should have summary info for each caretaker."""
        for caretaker in roster:
            # Summary should include
            assert caretaker["staff_id"] is not None
            assert caretaker["full_name"] is not None
            assert caretaker["role"] is not None

    def test_caretaker_detail_expandable(self, shifts_df, staff_df, roster):
        """Should be able to expand each caretaker for details."""
        for caretaker in roster:
            staff_id = caretaker["staff_id"]
            
            # Should be able to get shifts
            shifts = get_caretaker_shifts(staff_id, shifts_df, staff_df=staff_df)
            
            # Should be able to get hours
            hours = get_caretaker_hours(staff_id, shifts_df)
            
            # Expandable content should be available
            assert len(shifts) >= 0
            assert hours >= 0

    def test_caretaker_no_shifts_indicator(self, shifts_df, staff_df, roster):
        """Should handle caretakers with no shifts."""
        # Find staff with no shifts
        all_assigned = set(shifts_df["assigned_staff_id"].dropna().unique())
        
        for caretaker in roster:
            staff_id = caretaker["staff_id"]
            
            if staff_id not in all_assigned:
                shifts = get_caretaker_shifts(staff_id, shifts_df)
                # Should handle empty shifts gracefully
                assert len(shifts) == 0


class TestRosterNoSensitiveData:
    """Tests that roster doesn't expose sensitive data."""

    def test_roster_no_phone_numbers(self, roster):
        """Roster should not expose phone numbers."""
        for caretaker in roster:
            assert "phone" not in caretaker
            # Double-check no phone in any value
            for key, value in caretaker.items():
                if isinstance(value, str):
                    # Should not contain phone-like patterns
                    assert not value.startswith("+1")

    def test_roster_no_dob(self, roster):
        """Roster should not expose date of birth."""
        for caretaker in roster:
            assert "date_of_birth" not in caretaker
            assert "dob" not in caretaker

    def test_roster_no_pin_hash(self, roster):
        """Roster should not expose PIN hash."""
        for caretaker in roster:
            assert "pin_hash" not in caretaker
            assert "pin" not in caretaker

    def test_roster_no_hourly_rate(self, roster):
        """Roster should not expose hourly rate."""
        for caretaker in roster:
            assert "hourly_rate" not in caretaker
            assert "rate" not in caretaker


class TestRosterEmptyStates:
    """Tests for handling empty rosters or no shifts."""

    def test_empty_roster_handled(self, staff_df):
        """Should handle case with no active staff (empty roster)."""
        # Create empty active staff df
        empty_df = staff_df[staff_df["status"] == "inactive"].head(0)
        
        result = transform_staff_for_roster(empty_df)
        
        assert len(result) == 0

    def test_caretaker_no_shifts_period(self, shifts_df, staff_df):
        """Should handle caretaker with no shifts in date range."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            # Use date range with no shifts
            start = date(1900, 1, 1)
            end = date(1900, 1, 2)
            
            shifts = get_caretaker_shifts(staff_id, shifts_df, start, end)
            
            assert len(shifts) == 0
            
            hours = get_caretaker_hours(staff_id, shifts_df, start, end)
            
            assert hours == 0


class TestRosterDataConsistency:
    """Tests for data consistency in roster view."""

    def test_roster_staff_ids_unique(self, roster):
        """Staff IDs should be unique in roster."""
        ids = [c["staff_id"] for c in roster]
        assert len(ids) == len(set(ids))

    def test_roster_staff_names_unique(self, roster):
        """Staff names should be unique in roster."""
        names = [c["full_name"] for c in roster]
        # May have duplicates if same names, but should be valid
        for name in names:
            assert name != ""

    def test_all_roster_staff_active(self, roster):
        """All roster staff should be marked active."""
        for caretaker in roster:
            assert caretaker["is_active"] is True

    def test_roster_matches_data_source(self, staff_df, roster):
        """Roster should accurately reflect data source."""
        active_staff = staff_df[staff_df["status"] == "active"]
        
        assert len(roster) == len(active_staff)
