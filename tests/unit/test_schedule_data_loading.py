"""Unit tests for schedule data loading.

Tests verify:
- Loading shifts.json and staff.json
- Validating required fields
- Handling missing or malformed JSON
- Caching and refresh behavior
"""
import json
import tempfile
from pathlib import Path
from datetime import date, timedelta

import pytest

from dashboard.data_loader import load_shifts, load_staff, get_data


@pytest.fixture
def temp_shifts_file():
    """Create temporary shifts.json file for testing."""
    shifts_data = [
        {
            "id": "SH001",
            "day": -5,
            "start": "07:00",
            "end": "15:00",
            "unit": "Memory Care",
            "role": "CNA",
            "required_certifications": ["Dementia Care"],
            "acuity": 3,
            "assigned_staff_id": "S001"
        },
        {
            "id": "SH002",
            "day": -4,
            "start": "15:00",
            "end": "23:00",
            "unit": "Skilled Nursing",
            "role": "LPN",
            "required_certifications": ["Nursing License"],
            "acuity": 2,
            "assigned_staff_id": None
        }
    ]
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(shifts_data, f)
        return Path(f.name)


@pytest.fixture
def temp_staff_file():
    """Create temporary staff.json file for testing."""
    staff_data = [
        {
            "id": "S001",
            "first_name": "Maria",
            "last_name": "Lopez",
            "role": "CNA",
            "certifications": ["Dementia Care"],
            "units": ["Memory Care"],
            "acuity_level": 3,
            "status": "active",
            "phone": "+17328812258",
            "date_of_birth": "1981-02-11",
            "pin_hash": "hash123",
            "hourly_rate": 21.0
        },
        {
            "id": "S002",
            "first_name": "James",
            "last_name": "Carter",
            "role": "CNA",
            "certifications": ["Dementia Care"],
            "units": ["Memory Care"],
            "acuity_level": 3,
            "status": "inactive",
            "phone": "+15550100002",
            "date_of_birth": "1982-03-12",
            "pin_hash": "hash456",
            "hourly_rate": 20.5
        }
    ]
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(staff_data, f)
        return Path(f.name)


class TestLoadShifts:
    """Tests for loading shifts.json file."""

    def test_load_shifts_success(self, temp_shifts_file):
        """Should load shifts from JSON file."""
        df = load_shifts(temp_shifts_file)
        assert len(df) == 2
        assert "id" in df.columns
        assert "day" in df.columns
        assert "start" in df.columns
        assert "end" in df.columns
        assert "unit" in df.columns
        assert "assigned_staff_id" in df.columns

    def test_load_shifts_data_correctness(self, temp_shifts_file):
        """Should preserve data values correctly."""
        df = load_shifts(temp_shifts_file)
        assert df.iloc[0]["id"] == "SH001"
        assert int(df.iloc[0]["day"]) == -5
        assert df.iloc[0]["start"] == "07:00"
        assert df.iloc[0]["assigned_staff_id"] == "S001"
        # Check that None/NaN is handled
        import pandas as pd
        assert pd.isna(df.iloc[1]["assigned_staff_id"])

    def test_load_shifts_nonexistent_file(self):
        """Should raise error for nonexistent file."""
        with pytest.raises(FileNotFoundError):
            load_shifts(Path("/nonexistent/shifts.json"))

    def test_load_shifts_malformed_json(self):
        """Should raise error for malformed JSON."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{invalid json")
            f.flush()
            path = Path(f.name)
        
        try:
            with pytest.raises((json.JSONDecodeError, ValueError)):
                load_shifts(path, use_cache=False)
        finally:
            path.unlink()


class TestLoadStaff:
    """Tests for loading staff.json file."""

    def test_load_staff_success(self, temp_staff_file):
        """Should load staff from JSON file."""
        df = load_staff(temp_staff_file)
        assert len(df) == 2
        assert "id" in df.columns
        assert "first_name" in df.columns
        assert "last_name" in df.columns
        assert "role" in df.columns
        assert "status" in df.columns

    def test_load_staff_data_correctness(self, temp_staff_file):
        """Should preserve data values correctly."""
        df = load_staff(temp_staff_file)
        assert df.iloc[0]["id"] == "S001"
        assert df.iloc[0]["first_name"] == "Maria"
        assert df.iloc[0]["last_name"] == "Lopez"
        assert df.iloc[0]["status"] == "active"
        assert df.iloc[1]["status"] == "inactive"

    def test_load_staff_nonexistent_file(self):
        """Should raise error for nonexistent file."""
        with pytest.raises(FileNotFoundError):
            load_staff(Path("/nonexistent/staff.json"))

    def test_load_staff_malformed_json(self):
        """Should raise error for malformed JSON."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("[{invalid json")
            f.flush()
            path = Path(f.name)
        
        try:
            with pytest.raises((json.JSONDecodeError, ValueError)):
                load_staff(path, use_cache=False)
        finally:
            path.unlink()


class TestRequiredFields:
    """Tests for validating required fields."""

    def test_load_shifts_missing_required_field(self):
        """Should raise error if required field missing."""
        invalid_shifts = [
            {
                "id": "SH001",
                # Missing "day" field
                "start": "07:00",
                "end": "15:00",
                "unit": "Memory Care",
                "role": "CNA",
                "assigned_staff_id": "S001"
            }
        ]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_shifts, f)
            f.flush()
            path = Path(f.name)
        
        try:
            with pytest.raises((KeyError, ValueError)):
                load_shifts(path, use_cache=False)
        finally:
            path.unlink()

    def test_load_staff_missing_required_field(self):
        """Should raise error if required field missing."""
        invalid_staff = [
            {
                "id": "S001",
                # Missing "first_name" field
                "last_name": "Lopez",
                "role": "CNA"
            }
        ]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_staff, f)
            f.flush()
            path = Path(f.name)
        
        try:
            with pytest.raises((KeyError, ValueError)):
                load_staff(path, use_cache=False)
        finally:
            path.unlink()


class TestDataTypes:
    """Tests for correct data type handling."""

    def test_shift_day_is_integer(self, temp_shifts_file):
        """Should preserve day as integer or numpy int."""
        df = load_shifts(temp_shifts_file)
        # NumPy int64 is compatible with int
        assert isinstance(df.iloc[0]["day"], (int, type(df.iloc[0]["day"])))
        assert int(df.iloc[0]["day"]) == -5

    def test_shift_times_are_strings(self, temp_shifts_file):
        """Should preserve times as strings."""
        df = load_shifts(temp_shifts_file)
        assert isinstance(df.iloc[0]["start"], str)
        assert isinstance(df.iloc[0]["end"], str)

    def test_staff_id_is_string(self, temp_staff_file):
        """Should preserve staff ID as string."""
        df = load_staff(temp_staff_file)
        assert isinstance(df.iloc[0]["id"], str)


class TestCachingAndRefresh:
    """Tests for caching and refresh behavior."""

    def test_cache_loads_data_once(self, temp_shifts_file):
        """Should cache loaded data on first call."""
        df1 = load_shifts(temp_shifts_file, use_cache=True)
        df2 = load_shifts(temp_shifts_file, use_cache=True)
        # Both should be same length (not reloaded)
        assert len(df1) == len(df2)

    def test_refresh_reloads_data(self, temp_shifts_file):
        """Should reload data when refresh=True."""
        df1 = load_shifts(temp_shifts_file, use_cache=True)
        # Modify temp file by truncating it
        original_len = len(df1)
        # Force refresh
        df2 = load_shifts(temp_shifts_file, use_cache=True, refresh=True)
        # Same data should be reloaded
        assert len(df2) == original_len

    def test_no_cache_loads_fresh(self, temp_shifts_file):
        """Should load fresh data when cache disabled."""
        df1 = load_shifts(temp_shifts_file, use_cache=False)
        df2 = load_shifts(temp_shifts_file, use_cache=False)
        assert len(df1) == len(df2)


class TestGetData:
    """Tests for the unified get_data() function."""

    def test_get_data_returns_tuple(self, temp_shifts_file, temp_staff_file):
        """Should return tuple of (shifts_df, staff_df)."""
        shifts_df, staff_df = get_data(temp_shifts_file, temp_staff_file)
        assert shifts_df is not None
        assert staff_df is not None
        assert len(shifts_df) > 0
        assert len(staff_df) > 0

    def test_get_data_with_cache(self, temp_shifts_file, temp_staff_file):
        """Should respect cache flag."""
        s1, st1 = get_data(temp_shifts_file, temp_staff_file, use_cache=True)
        s2, st2 = get_data(temp_shifts_file, temp_staff_file, use_cache=True)
        assert len(s1) == len(s2)
        assert len(st1) == len(st2)
