"""Schedule View for displaying shifts in weekly calendar format.

Displays all shifts organized by date and time with filtering options.
"""
from datetime import date, timedelta
from typing import Tuple, List, Dict, Optional
import sys
from pathlib import Path as PathlibPath

import pandas as pd
import streamlit as st

# Add project root to path for imports
PROJECT_ROOT = PathlibPath(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import get_data, load_shifts, load_staff
from dashboard.transforms import (
    transform_shifts_for_schedule,
    get_schedule_by_date_range
)

DATA_DIR = PROJECT_ROOT / "data"


def get_week_dates(reference_date: date) -> Tuple[date, date]:
    """Get Monday and Sunday for the week containing reference_date.
    
    Args:
        reference_date: Any date in the week
        
    Returns:
        Tuple of (week_start_monday, week_end_sunday)
    """
    # Get Monday of this week (weekday() returns 0=Monday)
    week_start = reference_date - timedelta(days=reference_date.weekday())
    week_end = week_start + timedelta(days=6)
    return week_start, week_end


def get_this_week_dates() -> Tuple[date, date]:
    """Get Monday and Sunday for the current week.
    
    Returns:
        Tuple of (week_start_monday, week_end_sunday)
    """
    return get_week_dates(date.today())


def get_previous_week_dates(reference_date: date) -> Tuple[date, date]:
    """Get Monday and Sunday for the previous week.
    
    Args:
        reference_date: Reference date (use current if any date in week)
        
    Returns:
        Tuple of (prev_week_start, prev_week_end)
    """
    current_week_start, _ = get_week_dates(reference_date)
    prev_week_end = current_week_start - timedelta(days=1)
    return get_week_dates(prev_week_end)


def get_next_week_dates(reference_date: date) -> Tuple[date, date]:
    """Get Monday and Sunday for the next week.
    
    Args:
        reference_date: Reference date
        
    Returns:
        Tuple of (next_week_start, next_week_end)
    """
    _, current_week_end = get_week_dates(reference_date)
    next_week_start = current_week_end + timedelta(days=1)
    return get_week_dates(next_week_start)


def format_shift_display(shift: Dict) -> Dict:
    """Format shift data for UI display.
    
    Args:
        shift: DisplayShift dictionary
        
    Returns:
        Formatted shift with UI-ready fields
    """
    return {
        "id": shift["shift_id"],
        "date": shift["shift_date"],
        "date_display": shift["shift_datetime"],
        "time_range": f"{shift['start_time']} - {shift['end_time']}",
        "duration": f"{shift['duration_hours']:.1f}h",
        "caretaker": shift["caretaker_name"],
        "unit": shift["unit"],
        "role": shift["role"],
        "acuity": f"Acuity {shift['acuity']}",
        "is_assigned": shift["is_assigned"],
        "status": "Assigned" if shift["is_assigned"] else "UNASSIGNED"
    }


def render_schedule_view():
    """Render the Schedule View interface.
    
    This is the main entry point for the schedule view Streamlit page.
    """
    st.set_page_config(
        page_title="Schedule View | ShiftSaver",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.title("📅 Schedule View")
    
    # Load data
    try:
        shifts_df, staff_df = get_data(DATA_DIR / "shifts.json", DATA_DIR / "staff.json")
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return
    
    # Sidebar controls
    with st.sidebar:
        st.header("Filters & Navigation")
        
        # Week navigation
        st.subheader("Week Navigation")
        col1, col2, col3 = st.columns(3)
        
        # Store current week in session state
        if "current_week_start" not in st.session_state:
            st.session_state.current_week_start = date.today()
        
        with col1:
            if st.button("◀ Previous"):
                prev_start, _ = get_previous_week_dates(st.session_state.current_week_start)
                st.session_state.current_week_start = prev_start
                st.rerun()
        
        with col2:
            if st.button("🏠 Today"):
                st.session_state.current_week_start = date.today()
                st.rerun()
        
        with col3:
            if st.button("Next ▶"):
                _, next_end = get_next_week_dates(st.session_state.current_week_start)
                st.session_state.current_week_start = next_end - timedelta(days=6)
                st.rerun()
        
        # Display current week
        week_start, week_end = get_week_dates(st.session_state.current_week_start)
        st.write(f"**Week of {week_start.strftime('%b %d')} - {week_end.strftime('%b %d')}'")
        
        # Refresh button
        if st.button("🔄 Refresh Data"):
            st.cache_data.clear()
            st.rerun()
        
        st.divider()
        
        # Filters
        st.subheader("Filters")
        
        # Status filter
        status_options = ["All", "Assigned", "Unassigned"]
        selected_status = st.selectbox("Status", status_options, index=0)
        status_filter = None if selected_status == "All" else selected_status.lower()
        
        # Unit filter
        units = ["All"] + sorted(shifts_df["unit"].unique().tolist())
        selected_unit = st.selectbox("Unit", units, index=0)
        unit_filter = None if selected_unit == "All" else selected_unit
    
    # Main content
    st.write(f"**Week:** {week_start.strftime('%A, %B %d')} - {week_end.strftime('%A, %B %d')}")
    
    # Get filtered schedule
    display_shifts = get_schedule_by_date_range(
        shifts_df,
        staff_df,
        week_start,
        week_end,
        unit=unit_filter,
        status=status_filter
    )
    
    if not display_shifts:
        st.info("No shifts found for the selected filters.")
        return
    
    # Group by date
    shifts_by_date = {}
    for shift in display_shifts:
        date_key = shift["shift_date"].strftime("%A, %b %d")
        if date_key not in shifts_by_date:
            shifts_by_date[date_key] = []
        shifts_by_date[date_key].append(shift)
    
    # Display schedule
    for date_header in sorted(shifts_by_date.keys()):
        with st.container():
            st.subheader(date_header)
            
            day_shifts = shifts_by_date[date_header]
            
            # Create columns for better layout
            cols = st.columns([1, 2, 1, 1, 1])
            
            with cols[0]:
                st.write("**Time**")
            with cols[1]:
                st.write("**Caretaker**")
            with cols[2]:
                st.write("**Unit**")
            with cols[3]:
                st.write("**Role**")
            with cols[4]:
                st.write("**Duration**")
            
            # Display each shift
            for shift in day_shifts:
                formatted = format_shift_display(shift)
                
                cols = st.columns([1, 2, 1, 1, 1])
                
                with cols[0]:
                    st.write(formatted["time_range"])
                
                with cols[1]:
                    if formatted["is_assigned"]:
                        st.write(f"✅ {formatted['caretaker']}")
                    else:
                        st.warning(f"⚠️ {formatted['caretaker']}")
                
                with cols[2]:
                    st.write(formatted["unit"])
                
                with cols[3]:
                    st.write(formatted["role"])
                
                with cols[4]:
                    st.write(formatted["duration"])
                
                # Expandable details
                with st.expander(f"Details - {shift['shift_id']}"):
                    st.write(f"**Shift ID:** {shift['shift_id']}")
                    st.write(f"**Acuity Level:** {shift['acuity']}")
                    st.write(f"**Required Certifications:** {', '.join(shift.get('required_certifications', []))}")
                    if shift.get("assigned_staff_id"):
                        st.write(f"**Staff ID:** {shift['assigned_staff_id']}")
            
            st.divider()
    
    # Summary statistics
    st.subheader("Summary")
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Shifts", len(display_shifts))
    
    with col2:
        assigned = len([s for s in display_shifts if s["is_assigned"]])
        st.metric("Assigned", assigned)
    
    with col3:
        unassigned = len([s for s in display_shifts if not s["is_assigned"]])
        st.metric("Unassigned", unassigned)
    
    with col4:
        total_hours = sum(s["duration_hours"] for s in display_shifts)
        st.metric("Total Hours", f"{total_hours:.1f}")


if __name__ == "__main__":
    render_schedule_view()
