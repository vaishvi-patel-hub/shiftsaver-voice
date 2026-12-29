"""Data transformation utilities for Schedule and Roster views.

Transforms raw shifts and staff data into display models:
- DisplayShift: shift data with resolved caretaker name
- DisplayCaretaker: staff data filtered and prepared for roster
"""
from datetime import date, timedelta
from typing import List, Dict, Optional

import pandas as pd
import numpy as np


def convert_day_offset_to_date(day_offset: int, reference_date: Optional[date] = None) -> date:
    """Convert relative day offset to absolute date.
    
    Args:
        day_offset: Days relative to reference (0=today, -1=yesterday, 1=tomorrow)
        reference_date: Reference date (default: today)
        
    Returns:
        Absolute date
        
    Example:
        >>> convert_day_offset_to_date(0)  # Today
        >>> convert_day_offset_to_date(-5)  # 5 days ago
        >>> convert_day_offset_to_date(1)   # Tomorrow
    """
    if reference_date is None:
        reference_date = date.today()
    
    return reference_date + timedelta(days=day_offset)


def calculate_shift_duration(start_time: str, end_time: str) -> float:
    """Calculate shift duration in hours.
    
    Handles overnight shifts where end_time < start_time.
    
    Args:
        start_time: Start time in HH:MM format
        end_time: End time in HH:MM format
        
    Returns:
        Duration in hours (float)
        
    Example:
        >>> calculate_shift_duration("07:00", "15:00")  # 8.0
        >>> calculate_shift_duration("23:00", "07:00")  # 8.0 (overnight)
        >>> calculate_shift_duration("07:00", "11:30")  # 4.5
    """
    # Parse times
    start_h, start_m = map(int, start_time.split(':'))
    end_h, end_m = map(int, end_time.split(':'))
    
    # Convert to minutes
    start_minutes = start_h * 60 + start_m
    end_minutes = end_h * 60 + end_m
    
    # Handle overnight shift (end < start means crosses midnight)
    if end_minutes <= start_minutes:
        # Crosses midnight: add 24 hours to end time
        end_minutes += 24 * 60
    
    # Calculate duration in minutes then convert to hours
    duration_minutes = end_minutes - start_minutes
    duration_hours = duration_minutes / 60
    
    return duration_hours


def resolve_staff_name(staff_id: Optional[str], staff_df: pd.DataFrame) -> str:
    """Resolve staff ID to full name.
    
    Args:
        staff_id: Staff ID to lookup (or None for unassigned)
        staff_df: Staff DataFrame with columns: id, first_name, last_name
        
    Returns:
        Full name ("First Last"), or special values:
        - "UNASSIGNED" if staff_id is None or empty
        - "Unknown Staff (ID: S123)" if ID not found in staff_df
        
    Example:
        >>> resolve_staff_name("S001", staff_df)
        'Maria Lopez'
        >>> resolve_staff_name(None, staff_df)
        'UNASSIGNED'
        >>> resolve_staff_name("S999", staff_df)
        'Unknown Staff (ID: S999)'
    """
    # Handle None or NaN values
    if staff_id is None or pd.isna(staff_id):
        return "UNASSIGNED"
    
    # Handle empty string
    if staff_id == "":
        return "UNASSIGNED"
    
    # Look up staff by ID
    matching = staff_df[staff_df["id"] == staff_id]
    
    if len(matching) == 0:
        return f"Unknown Staff (ID: {staff_id})"
    
    row = matching.iloc[0]
    first_name = row.get("first_name", "")
    last_name = row.get("last_name", "")
    
    return f"{first_name} {last_name}".strip()


def create_display_shift(shift: Dict, staff_df: pd.DataFrame) -> Dict:
    """Create DisplayShift from raw shift data.
    
    Args:
        shift: Raw shift dictionary with keys: id, day, start, end, unit, 
               role, acuity, assigned_staff_id
        staff_df: Staff DataFrame for ID resolution
        
    Returns:
        DisplayShift dictionary with:
        - shift_id: Original shift ID
        - shift_date: Absolute date (date object)
        - shift_datetime: Date formatted as string
        - start_time: HH:MM
        - end_time: HH:MM
        - duration_hours: Calculated hours
        - caretaker_name: Resolved name or UNASSIGNED
        - caretaker_id: Original staff ID or None
        - unit: Unit name
        - role: Shift role
        - acuity: Acuity level
        - is_assigned: Boolean whether shift is assigned
    """
    shift_date = convert_day_offset_to_date(shift["day"])
    caretaker_name = resolve_staff_name(shift.get("assigned_staff_id"), staff_df)
    duration = calculate_shift_duration(shift["start"], shift["end"])
    
    return {
        "shift_id": shift["id"],
        "shift_date": shift_date,
        "shift_datetime": shift_date.strftime("%A, %b %d"),
        "start_time": shift["start"],
        "end_time": shift["end"],
        "duration_hours": duration,
        "caretaker_name": caretaker_name,
        "caretaker_id": shift.get("assigned_staff_id"),
        "unit": shift["unit"],
        "role": shift["role"],
        "acuity": shift.get("acuity"),
        "is_assigned": shift.get("assigned_staff_id") is not None
    }


def create_display_caretaker(staff: Dict) -> Dict:
    """Create DisplayCaretaker from raw staff data.
    
    Excludes sensitive fields (phone, DOB, PIN hash, hourly_rate).
    
    Args:
        staff: Raw staff dictionary
        
    Returns:
        DisplayCaretaker dictionary with:
        - staff_id: Staff ID
        - full_name: "First Last"
        - role: Staff role
        - is_active: Boolean whether status is "active"
        - certifications: List of certifications
        - units: List of authorized units
        - acuity_level: Max acuity level staff can handle
    """
    return {
        "staff_id": staff["id"],
        "full_name": f"{staff['first_name']} {staff['last_name']}".strip(),
        "role": staff.get("role"),
        "is_active": staff.get("status") == "active",
        "certifications": staff.get("certifications", []),
        "units": staff.get("units", []),
        "acuity_level": staff.get("acuity_level")
    }


def transform_shifts_for_schedule(
    shifts_df: pd.DataFrame,
    staff_df: pd.DataFrame
) -> List[Dict]:
    """Transform all shifts for schedule view display.
    
    Args:
        shifts_df: Shifts DataFrame
        staff_df: Staff DataFrame
        
    Returns:
        List of DisplayShift dictionaries sorted by date and time
    """
    display_shifts = []
    
    for _, shift_row in shifts_df.iterrows():
        shift_dict = shift_row.to_dict()
        display_shift = create_display_shift(shift_dict, staff_df)
        display_shifts.append(display_shift)
    
    # Sort by date then start time
    display_shifts.sort(
        key=lambda x: (x["shift_date"], x["start_time"])
    )
    
    return display_shifts


def transform_staff_for_roster(staff_df: pd.DataFrame) -> List[Dict]:
    """Transform staff for roster view display.
    
    Includes only active staff.
    
    Args:
        staff_df: Staff DataFrame
        
    Returns:
        List of DisplayCaretaker dictionaries for active staff only
    """
    active_staff = staff_df[staff_df["status"] == "active"]
    
    display_caretakers = []
    for _, staff_row in active_staff.iterrows():
        staff_dict = staff_row.to_dict()
        display_caretaker = create_display_caretaker(staff_dict)
        display_caretakers.append(display_caretaker)
    
    # Sort by name
    display_caretakers.sort(key=lambda x: x["full_name"])
    
    return display_caretakers


def get_caretaker_shifts(
    staff_id: str,
    shifts_df: pd.DataFrame,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    staff_df: Optional[pd.DataFrame] = None
) -> List[Dict]:
    """Get all shifts assigned to a caretaker for a date range.
    
    Args:
        staff_id: Staff ID to lookup
        shifts_df: Shifts DataFrame
        start_date: Optional start date filter
        end_date: Optional end date filter
        staff_df: Optional staff DataFrame (for caretaker name resolution)
        
    Returns:
        List of DisplayShift dictionaries sorted by date and time
    """
    # Filter shifts by staff ID
    caretaker_shifts = shifts_df[shifts_df["assigned_staff_id"] == staff_id].copy()
    
    # Convert day offsets to dates and filter by range
    caretaker_shifts["shift_date"] = caretaker_shifts["day"].apply(
        convert_day_offset_to_date
    )
    
    if start_date:
        caretaker_shifts = caretaker_shifts[caretaker_shifts["shift_date"] >= start_date]
    
    if end_date:
        caretaker_shifts = caretaker_shifts[caretaker_shifts["shift_date"] <= end_date]
    
    # Transform to display format
    if staff_df is None:
        # Create minimal staff_df for name resolution
        staff_df = pd.DataFrame([{"id": staff_id, "first_name": "", "last_name": ""}])
    
    display_shifts = []
    for _, shift_row in caretaker_shifts.iterrows():
        shift_dict = shift_row.drop("shift_date").to_dict()
        display_shift = create_display_shift(shift_dict, staff_df)
        display_shifts.append(display_shift)
    
    # Sort by date then time
    display_shifts.sort(key=lambda x: (x["shift_date"], x["start_time"]))
    
    return display_shifts


def get_caretaker_hours(
    staff_id: str,
    shifts_df: pd.DataFrame,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> float:
    """Calculate total hours for a caretaker.
    
    Args:
        staff_id: Staff ID to lookup
        shifts_df: Shifts DataFrame
        start_date: Optional start date filter
        end_date: Optional end date filter
        
    Returns:
        Total hours (float)
        
    Example:
        >>> get_caretaker_hours("S001", shifts_df)  # All shifts
        >>> get_caretaker_hours("S001", shifts_df, date(2024,12,25), date(2024,12,31))  # Date range
    """
    # Filter shifts by staff ID
    caretaker_shifts = shifts_df[shifts_df["assigned_staff_id"] == staff_id].copy()
    
    # Convert day offsets to dates and filter by range
    caretaker_shifts["shift_date"] = caretaker_shifts["day"].apply(
        convert_day_offset_to_date
    )
    
    if start_date:
        caretaker_shifts = caretaker_shifts[caretaker_shifts["shift_date"] >= start_date]
    
    if end_date:
        caretaker_shifts = caretaker_shifts[caretaker_shifts["shift_date"] <= end_date]
    
    # Calculate total hours
    total_hours = 0.0
    for _, shift_row in caretaker_shifts.iterrows():
        duration = calculate_shift_duration(shift_row["start"], shift_row["end"])
        total_hours += duration
    
    return total_hours


def get_schedule_by_date_range(
    shifts_df: pd.DataFrame,
    staff_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    unit: Optional[str] = None,
    status: Optional[str] = None  # "assigned" or "unassigned"
) -> List[Dict]:
    """Get schedule for a date range with optional filters.
    
    Args:
        shifts_df: Shifts DataFrame
        staff_df: Staff DataFrame
        start_date: Start date (inclusive)
        end_date: End date (inclusive)
        unit: Optional unit filter
        status: Optional status filter ("assigned" or "unassigned")
        
    Returns:
        List of DisplayShift dictionaries sorted by date and time
    """
    # Convert day offsets to dates
    shifts_copy = shifts_df.copy()
    shifts_copy["shift_date"] = shifts_copy["day"].apply(convert_day_offset_to_date)
    
    # Filter by date range
    shifts_copy = shifts_copy[
        (shifts_copy["shift_date"] >= start_date) &
        (shifts_copy["shift_date"] <= end_date)
    ]
    
    # Filter by unit
    if unit:
        shifts_copy = shifts_copy[shifts_copy["unit"] == unit]
    
    # Filter by status
    if status == "assigned":
        shifts_copy = shifts_copy[shifts_copy["assigned_staff_id"].notna()]
    elif status == "unassigned":
        shifts_copy = shifts_copy[shifts_copy["assigned_staff_id"].isna()]
    
    # Transform to display format
    display_shifts = []
    for _, shift_row in shifts_copy.iterrows():
        shift_dict = shift_row.drop("shift_date").to_dict()
        display_shift = create_display_shift(shift_dict, staff_df)
        display_shifts.append(display_shift)
    
    # Sort by date then time
    display_shifts.sort(key=lambda x: (x["shift_date"], x["start_time"]))
    
    return display_shifts
