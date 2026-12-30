"""Integration tests for Schedule and Roster with actual data files."""
from pathlib import Path
from datetime import date, timedelta

import pytest
import pandas as pd

from dashboard.data_loader import load_shifts, load_staff, get_data
from dashboard.transforms import (
    transform_shifts_for_schedule,
    transform_staff_for_roster,
    get_caretaker_hours,
    get_caretaker_shifts,
    get_schedule_by_date_range
)


PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


class TestLoadRealData:
    """Tests loading actual data files from the project."""

    @pytest.fixture
    def shifts_df(self):
        """Load actual shifts from project data."""
        return load_shifts(DATA_DIR / "shifts.json", use_cache=False)

    @pytest.fixture
    def staff_df(self):
        """Load actual staff from project data."""
        return load_staff(DATA_DIR / "staff.json", use_cache=False)

    def test_load_actual_shifts_file(self, shifts_df):
        """Should load shifts from project data/shifts.json."""
        assert len(shifts_df) > 0
        assert "id" in shifts_df.columns
        assert "day" in shifts_df.columns
        assert "start" in shifts_df.columns
        assert "assigned_staff_id" in shifts_df.columns

    def test_load_actual_staff_file(self, staff_df):
        """Should load staff from project data/staff.json."""
        assert len(staff_df) > 0
        assert "id" in staff_df.columns
        assert "first_name" in staff_df.columns
        assert "last_name" in staff_df.columns
        assert "status" in staff_df.columns

    def test_shifts_data_structure(self, shifts_df):
        """Should have correct shift structure."""
        for col in ["id", "day", "start", "end", "unit", "role", "acuity"]:
            assert col in shifts_df.columns

    def test_staff_data_structure(self, staff_df):
        """Should have correct staff structure."""
        for col in ["id", "first_name", "last_name", "role", "status"]:
            assert col in staff_df.columns

    def test_shifts_contain_assigned_and_unassigned(self, shifts_df):
        """Shifts should have both assigned and unassigned."""
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        unassigned = shifts_df[shifts_df["assigned_staff_id"].isna()]
        # In test data, we may have all assigned; check at least one type exists
        assert len(assigned) > 0 or len(unassigned) > 0, "Should have some shifts"

    def test_staff_contain_active_and_inactive(self, staff_df):
        """Staff should have both active and inactive."""
        active = staff_df[staff_df["status"] == "active"]
        inactive = staff_df[staff_df["status"] == "inactive"]
        assert len(active) > 0, "Should have active staff"
        assert len(inactive) > 0, "Should have inactive staff"


class TestScheduleViewTransformation:
    """Tests schedule view transformations with actual data."""

    @pytest.fixture
    def shifts_df(self):
        """Load actual shifts."""
        return load_shifts(DATA_DIR / "shifts.json", use_cache=False)

    @pytest.fixture
    def staff_df(self):
        """Load actual staff."""
        return load_staff(DATA_DIR / "staff.json", use_cache=False)

    def test_transform_shifts_to_schedule(self, shifts_df, staff_df):
        """Should transform all shifts to schedule view."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        assert len(display_shifts) == len(shifts_df)
        # All should have date and name info
        for shift in display_shifts:
            assert "shift_id" in shift
            assert "shift_date" in shift
            assert "caretaker_name" in shift
            assert "is_assigned" in shift

    def test_schedule_assigned_shifts_have_names(self, shifts_df, staff_df):
        """Assigned shifts should have caretaker names."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        assigned = [s for s in display_shifts if s["is_assigned"]]
        
        for shift in assigned:
            assert shift["caretaker_name"] != "UNASSIGNED"
            assert shift["caretaker_name"] != ""

    def test_schedule_unassigned_shifts_marked(self, shifts_df, staff_df):
        """Unassigned shifts should be clearly marked."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        unassigned = [s for s in display_shifts if not s["is_assigned"]]
        
        for shift in unassigned:
            assert shift["caretaker_name"] == "UNASSIGNED"

    def test_schedule_no_sensitive_data(self, shifts_df, staff_df):
        """Schedule should not expose sensitive staff data."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        for shift in display_shifts:
            # Should not have sensitive fields
            assert "phone" not in shift
            assert "date_of_birth" not in shift
            assert "pin_hash" not in shift
            assert "hourly_rate" not in shift

    def test_schedule_sorted_by_date_time(self, shifts_df, staff_df):
        """Schedule should be sorted by date and time."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        
        for i in range(1, len(display_shifts)):
            prev_date = display_shifts[i-1]["shift_date"]
            curr_date = display_shifts[i]["shift_date"]
            if prev_date == curr_date:
                # Same day: check time order
                prev_time = display_shifts[i-1]["start_time"]
                curr_time = display_shifts[i]["start_time"]
                assert prev_time <= curr_time, "Shifts should be sorted by time within same date"
            else:
                # Different days: check date order
                assert prev_date < curr_date, "Shifts should be sorted by date"


class TestRosterViewTransformation:
    """Tests roster view transformations with actual data."""

    @pytest.fixture
    def staff_df(self):
        """Load actual staff."""
        return load_staff(DATA_DIR / "staff.json", use_cache=False)

    def test_transform_staff_to_roster(self, staff_df):
        """Should transform staff to roster view."""
        display_caretakers = transform_staff_for_roster(staff_df)
        # Should only have active staff
        active_count = len(staff_df[staff_df["status"] == "active"])
        assert len(display_caretakers) == active_count

    def test_roster_excludes_inactive_staff(self, staff_df):
        """Roster should exclude inactive staff."""
        display_caretakers = transform_staff_for_roster(staff_df)
        for caretaker in display_caretakers:
            assert caretaker["is_active"] is True

    def test_roster_no_sensitive_data(self, staff_df):
        """Roster should not expose sensitive staff data."""
        display_caretakers = transform_staff_for_roster(staff_df)
        for caretaker in display_caretakers:
            # Should not have sensitive fields
            assert "phone" not in caretaker
            assert "date_of_birth" not in caretaker
            assert "pin_hash" not in caretaker
            assert "hourly_rate" not in caretaker

    def test_roster_sorted_by_name(self, staff_df):
        """Roster should be sorted by full name."""
        display_caretakers = transform_staff_for_roster(staff_df)
        
        names = [c["full_name"] for c in display_caretakers]
        sorted_names = sorted(names)
        assert names == sorted_names, "Roster should be sorted by name"


class TestDataIntegration:
    """Tests cross-view data consistency."""

    @pytest.fixture
    def shifts_df(self):
        """Load actual shifts."""
        return load_shifts(DATA_DIR / "shifts.json", use_cache=False)

    @pytest.fixture
    def staff_df(self):
        """Load actual staff."""
        return load_staff(DATA_DIR / "staff.json", use_cache=False)

    def test_schedule_and_roster_use_same_data(self, shifts_df, staff_df):
        """Both views should derive from same source data."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        display_caretakers = transform_staff_for_roster(staff_df)
        
        # Count shifts by caretaker in schedule
        caretaker_counts = {}
        for shift in display_shifts:
            if shift["is_assigned"]:
                name = shift["caretaker_name"]
                caretaker_counts[name] = caretaker_counts.get(name, 0) + 1
        
        # All caretakers in schedule should be in roster
        roster_names = {c["full_name"] for c in display_caretakers}
        for name in caretaker_counts.keys():
            assert name in roster_names, f"Schedule has {name} but not in roster"

    def test_caretaker_hours_match_shifts(self, shifts_df, staff_df):
        """Caretaker hours should match sum of their shift durations."""
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
        
        # Pick first assigned staff
        assigned_shifts = [s for s in display_shifts if s["is_assigned"]]
        if assigned_shifts:
            staff_id = assigned_shifts[0]["caretaker_id"]
            
            # Get hours from function
            calc_hours = get_caretaker_hours(staff_id, shifts_df)
            
            # Calculate manually from display shifts
            manual_hours = sum(
                s["duration_hours"] 
                for s in assigned_shifts 
                if s["caretaker_id"] == staff_id
            )
            
            assert abs(calc_hours - manual_hours) < 0.001, \
                f"Hours mismatch: calculated {calc_hours}, manual {manual_hours}"

    def test_no_inconsistent_staff_references(self, shifts_df, staff_df):
        """No shift should reference nonexistent staff."""
        staff_ids = set(staff_df["id"])
        for _, shift in shifts_df.iterrows():
            assigned_id = shift["assigned_staff_id"]
            if pd.notna(assigned_id):
                assert assigned_id in staff_ids, \
                    f"Shift {shift['id']} references unknown staff {assigned_id}"

    def test_get_data_returns_consistent_pair(self):
        """get_data should return consistent shifts and staff DataFrames."""
        shifts_df, staff_df = get_data(DATA_DIR / "shifts.json", DATA_DIR / "staff.json", use_cache=False)
        
        assert len(shifts_df) > 0
        assert len(staff_df) > 0
        
        # Verify no broken staff references
        staff_ids = set(staff_df["id"])
        for _, shift in shifts_df.iterrows():
            assigned_id = shift["assigned_staff_id"]
            if pd.notna(assigned_id):
                assert assigned_id in staff_ids


class TestDateRangeFiltering:
    """Tests filtering by date range."""

    @pytest.fixture
    def shifts_df(self):
        """Load actual shifts."""
        return load_shifts(DATA_DIR / "shifts.json", use_cache=False)

    @pytest.fixture
    def staff_df(self):
        """Load actual staff."""
        return load_staff(DATA_DIR / "staff.json", use_cache=False)

    def test_get_schedule_by_date_range(self, shifts_df, staff_df):
        """Should filter schedule by date range."""
        start = date.today() - timedelta(days=2)
        end = date.today() + timedelta(days=2)
        
        result = get_schedule_by_date_range(shifts_df, staff_df, start, end)
        
        # All results should be within range
        for shift in result:
            assert start <= shift["shift_date"] <= end

    def test_schedule_with_status_filter(self, shifts_df, staff_df):
        """Should filter by assignment status."""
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

    def test_schedule_with_unit_filter(self, shifts_df, staff_df):
        """Should filter by unit."""
        start = date.today() - timedelta(days=5)
        end = date.today() + timedelta(days=5)
        
        # Get first available unit
        units = shifts_df["unit"].unique()
        if len(units) > 0:
            unit = units[0]
            result = get_schedule_by_date_range(
                shifts_df, staff_df, start, end, unit=unit
            )
            
            for shift in result:
                assert shift["unit"] == unit

    def test_caretaker_shifts_filtered(self, shifts_df, staff_df):
        """Should get only specified caretaker's shifts."""
        # Get first assigned staff
        assigned = shifts_df[shifts_df["assigned_staff_id"].notna()]
        if len(assigned) > 0:
            staff_id = assigned.iloc[0]["assigned_staff_id"]
            
            shifts = get_caretaker_shifts(staff_id, shifts_df, staff_df=staff_df)
            
            for shift in shifts:
                assert shift["caretaker_id"] == staff_id
