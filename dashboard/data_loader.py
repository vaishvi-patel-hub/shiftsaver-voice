"""Data loading utilities for Schedule and Roster views.

Loads shifts.json and staff.json with:
- JSON parsing and validation
- Required field checking
- Pandas DataFrame conversion
- Streamlit caching and refresh
"""
from pathlib import Path
from typing import Tuple, Optional
import json

import pandas as pd
import streamlit as st


REQUIRED_SHIFT_FIELDS = {
    "id", "day", "start", "end", "unit", "role", 
    "required_certifications", "acuity", "assigned_staff_id"
}

REQUIRED_STAFF_FIELDS = {
    "id", "first_name", "last_name", "role", "certifications",
    "units", "acuity_level", "status"
}


def _validate_shifts_schema(shifts_data: list) -> None:
    """Validate that all shifts have required fields.
    
    Args:
        shifts_data: List of shift dictionaries
        
    Raises:
        ValueError: If any required field is missing
        KeyError: If field structure is invalid
    """
    if not isinstance(shifts_data, list):
        raise ValueError("Shifts data must be a list")
    
    if not shifts_data:
        return  # Empty list is valid
    
    for i, shift in enumerate(shifts_data):
        if not isinstance(shift, dict):
            raise ValueError(f"Shift {i} is not a dictionary")
        
        missing_fields = REQUIRED_SHIFT_FIELDS - set(shift.keys())
        if missing_fields:
            raise KeyError(
                f"Shift {i} ({shift.get('id', 'unknown')}) missing fields: {missing_fields}"
            )
        
        # Validate field types
        if not isinstance(shift.get("id"), str):
            raise ValueError(f"Shift {i}: 'id' must be string")
        if not isinstance(shift.get("day"), int):
            raise ValueError(f"Shift {i}: 'day' must be integer")
        if not isinstance(shift.get("start"), str):
            raise ValueError(f"Shift {i}: 'start' must be string (HH:MM format)")
        if not isinstance(shift.get("end"), str):
            raise ValueError(f"Shift {i}: 'end' must be string (HH:MM format)")


def _validate_staff_schema(staff_data: list) -> None:
    """Validate that all staff have required fields.
    
    Args:
        staff_data: List of staff dictionaries
        
    Raises:
        ValueError: If any required field is missing
        KeyError: If field structure is invalid
    """
    if not isinstance(staff_data, list):
        raise ValueError("Staff data must be a list")
    
    if not staff_data:
        return  # Empty list is valid
    
    for i, staff in enumerate(staff_data):
        if not isinstance(staff, dict):
            raise ValueError(f"Staff {i} is not a dictionary")
        
        missing_fields = REQUIRED_STAFF_FIELDS - set(staff.keys())
        if missing_fields:
            raise KeyError(
                f"Staff {i} ({staff.get('id', 'unknown')}) missing fields: {missing_fields}"
            )
        
        # Validate field types
        if not isinstance(staff.get("id"), str):
            raise ValueError(f"Staff {i}: 'id' must be string")
        if not isinstance(staff.get("first_name"), str):
            raise ValueError(f"Staff {i}: 'first_name' must be string")
        if not isinstance(staff.get("last_name"), str):
            raise ValueError(f"Staff {i}: 'last_name' must be string")


def load_shifts(
    filepath: Path,
    use_cache: bool = True,
    refresh: bool = False
) -> pd.DataFrame:
    """Load shifts from shifts.json file.
    
    Args:
        filepath: Path to shifts.json
        use_cache: Whether to cache with Streamlit
        refresh: Force refresh even if cached
        
    Returns:
        DataFrame with columns: id, day, start, end, unit, role, 
                               required_certifications, acuity, assigned_staff_id
        
    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If JSON is invalid
        ValueError: If data schema is invalid
        KeyError: If required fields missing
    """
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"Shifts file not found: {filepath}")
    
    def _load_impl():
        with open(filepath, 'r') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON in {filepath}: {e}")
        
        _validate_shifts_schema(data)
        df = pd.DataFrame(data)
        return df
    
    if use_cache and not refresh:
        @st.cache_data(show_spinner=False)
        def _cached():
            return _load_impl()
        return _cached()
    else:
        return _load_impl()


def load_staff(
    filepath: Path,
    use_cache: bool = True,
    refresh: bool = False
) -> pd.DataFrame:
    """Load staff from staff.json file.
    
    Args:
        filepath: Path to staff.json
        use_cache: Whether to cache with Streamlit
        refresh: Force refresh even if cached
        
    Returns:
        DataFrame with columns: id, first_name, last_name, role, certifications,
                               units, acuity_level, status, (and sensitive fields)
        
    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If JSON is invalid
        ValueError: If data schema is invalid
        KeyError: If required fields missing
    """
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"Staff file not found: {filepath}")
    
    def _load_impl():
        with open(filepath, 'r') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON in {filepath}: {e}")
        
        _validate_staff_schema(data)
        df = pd.DataFrame(data)
        return df
    
    if use_cache and not refresh:
        @st.cache_data(show_spinner=False)
        def _cached():
            return _load_impl()
        return _cached()
    else:
        return _load_impl()


def get_data(
    shifts_path: Path,
    staff_path: Path,
    use_cache: bool = True,
    refresh: bool = False
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Load both shifts and staff data.
    
    Args:
        shifts_path: Path to shifts.json
        staff_path: Path to staff.json
        use_cache: Whether to cache with Streamlit
        refresh: Force refresh even if cached
        
    Returns:
        Tuple of (shifts_df, staff_df)
        
    Raises:
        FileNotFoundError: If either file doesn't exist
        ValueError: If JSON or schema invalid
    """
    shifts_df = load_shifts(shifts_path, use_cache=use_cache, refresh=refresh)
    staff_df = load_staff(staff_path, use_cache=use_cache, refresh=refresh)
    
    return shifts_df, staff_df
