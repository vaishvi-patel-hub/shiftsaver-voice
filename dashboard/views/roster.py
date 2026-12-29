"""Caretaker Roster View for displaying staff assignments and workload.

Displays a consolidated roster showing each caretaker's assigned shifts
and total hours worked for selected periods.
"""
from datetime import date, timedelta
from typing import List, Dict, Optional
import sys
from pathlib import Path as PathlibPath

import pandas as pd
import streamlit as st

# Add project root to path for imports
PROJECT_ROOT = PathlibPath(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import get_data, load_shifts, load_staff
from dashboard.transforms import (
    transform_staff_for_roster,
    get_caretaker_shifts,
    get_caretaker_hours
)

DATA_DIR = PROJECT_ROOT / "data"


def format_caretaker_summary(caretaker: Dict, shifts_df: pd.DataFrame) -> Dict:
    """Format caretaker data for UI display.
    
    Args:
        caretaker: DisplayCaretaker dictionary
        shifts_df: Shifts DataFrame for calculating hours
        
    Returns:
        Formatted caretaker with UI-ready fields
    """
    total_hours = get_caretaker_hours(caretaker["staff_id"], shifts_df)
    
    return {
        "id": caretaker["staff_id"],
        "name": caretaker["full_name"],
        "role": caretaker["role"],
        "total_hours": f"{total_hours:.1f}h",
        "total_hours_numeric": total_hours,
        "certifications": ", ".join(caretaker["certifications"]),
        "units": ", ".join(caretaker["units"]),
        "acuity": f"Level {caretaker['acuity_level']}" if caretaker['acuity_level'] else "N/A"
    }


def render_roster_view():
    """Render the Caretaker Roster View interface.
    
    This is the main entry point for the roster view Streamlit page.
    """
    st.set_page_config(
        page_title="Caretaker Roster | ShiftSaver",
        layout="wide",
        initial_sidebar_state="expanded"
    )
    
    st.title("👥 Caretaker Roster")
    
    # Load data
    try:
        shifts_df, staff_df = get_data(DATA_DIR / "shifts.json", DATA_DIR / "staff.json")
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return
    
    # Sidebar controls
    with st.sidebar:
        st.header("Filters & Options")
        
        # Date range filter
        st.subheader("Date Range")
        date_option = st.radio("View period", ["This week", "This month", "Custom"])
        
        if date_option == "This week":
            today = date.today()
            week_start = today - timedelta(days=today.weekday())
            week_end = week_start + timedelta(days=6)
            start_date = week_start
            end_date = week_end
        elif date_option == "This month":
            today = date.today()
            start_date = date(today.year, today.month, 1)
            if today.month == 12:
                end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)
        else:  # Custom
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input("Start date", value=date.today() - timedelta(days=7))
            with col2:
                end_date = st.date_input("End date", value=date.today())
        
        st.write(f"**Period:** {start_date.strftime('%b %d')} - {end_date.strftime('%b %d')}")
        
        # Unit filter
        st.subheader("Filters")
        units = ["All"] + sorted(shifts_df["unit"].unique().tolist())
        selected_unit = st.selectbox("Unit", units, index=0)
        unit_filter = None if selected_unit == "All" else selected_unit
        
        # Sort option
        sort_by = st.radio("Sort by", ["Name", "Total Hours"])
        
        # Refresh button
        if st.button("🔄 Refresh Data"):
            st.cache_data.clear()
            st.rerun()
    
    # Get roster
    roster = transform_staff_for_roster(staff_df)
    
    if not roster:
        st.warning("No active caretakers in roster.")
        return
    
    # Format summary for all caretakers
    summaries = [format_caretaker_summary(c, shifts_df) for c in roster]
    
    # Sort
    if sort_by == "Total Hours":
        summaries.sort(key=lambda x: x["total_hours_numeric"], reverse=True)
    
    # Display roster
    st.write(f"**Active Staff:** {len(summaries)} caretakers")
    
    # Summary statistics
    col1, col2, col3, col4 = st.columns(4)
    
    total_hours_all = sum(s["total_hours_numeric"] for s in summaries)
    
    with col1:
        st.metric("Total Caretakers", len(summaries))
    
    with col2:
        avg_hours = total_hours_all / len(summaries) if summaries else 0
        st.metric("Avg Hours per Caretaker", f"{avg_hours:.1f}h")
    
    with col3:
        st.metric("Total Hours", f"{total_hours_all:.1f}h")
    
    with col4:
        # Count assignments
        assigned_shifts = shifts_df[shifts_df["assigned_staff_id"].notna()]
        st.metric("Total Assigned Shifts", len(assigned_shifts))
    
    st.divider()
    
    # Display each caretaker
    for summary in summaries:
        caretaker_id = summary["id"]
        
        with st.container():
            # Collapsible header
            with st.expander(
                f"👤 {summary['name']} ({summary['role']}) - {summary['total_hours']}",
                expanded=False
            ):
                # Summary row
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.write(f"**ID:** {summary['id']}")
                
                with col2:
                    st.write(f"**Role:** {summary['role']}")
                
                with col3:
                    st.write(f"**Acuity Level:** {summary['acuity']}")
                
                with col4:
                    st.write(f"**Total Hours:** {summary['total_hours']}")
                
                st.divider()
                
                # Certifications and units
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write(f"**Certifications:**")
                    if summary['certifications']:
                        for cert in summary['certifications'].split(", "):
                            st.write(f"  • {cert}")
                    else:
                        st.write("*No certifications*")
                
                with col2:
                    st.write(f"**Authorized Units:**")
                    if summary['units']:
                        for unit in summary['units'].split(", "):
                            st.write(f"  • {unit}")
                    else:
                        st.write("*No units*")
                
                st.divider()
                
                # Assigned shifts
                st.subheader(f"Assigned Shifts: {start_date.strftime('%b %d')} - {end_date.strftime('%b %d')}")
                
                shifts = get_caretaker_shifts(caretaker_id, shifts_df, start_date, end_date, staff_df=staff_df)
                
                if not shifts:
                    st.info(f"No shifts assigned in this period.")
                else:
                    # Group by date
                    shifts_by_date = {}
                    for shift in shifts:
                        date_key = shift["shift_date"].strftime("%A, %b %d")
                        if date_key not in shifts_by_date:
                            shifts_by_date[date_key] = []
                        shifts_by_date[date_key].append(shift)
                    
                    # Display shifts by date
                    for date_header in sorted(shifts_by_date.keys()):
                        with st.container():
                            st.write(f"**{date_header}**")
                            
                            day_shifts = shifts_by_date[date_header]
                            day_hours = sum(s["duration_hours"] for s in day_shifts)
                            
                            # Create table-like display
                            cols = st.columns([2, 1, 1, 1, 1])
                            
                            with cols[0]:
                                st.write("*Time*")
                            with cols[1]:
                                st.write("*Unit*")
                            with cols[2]:
                                st.write("*Role*")
                            with cols[3]:
                                st.write("*Duration*")
                            with cols[4]:
                                st.write("*Acuity*")
                            
                            for shift in day_shifts:
                                cols = st.columns([2, 1, 1, 1, 1])
                                
                                with cols[0]:
                                    st.write(f"{shift['start_time']} - {shift['end_time']}")
                                
                                with cols[1]:
                                    st.write(shift["unit"])
                                
                                with cols[2]:
                                    st.write(shift["role"])
                                
                                with cols[3]:
                                    st.write(f"{shift['duration_hours']:.1f}h")
                                
                                with cols[4]:
                                    st.write(f"Level {shift['acuity']}")
                            
                            st.write(f"**Daily Total:** {day_hours:.1f} hours")
                            st.divider()
                
                # Period summary for this caretaker
                period_hours = get_caretaker_hours(caretaker_id, shifts_df, start_date, end_date)
                st.write(f"**Period Total:** {period_hours:.1f} hours")


if __name__ == "__main__":
    render_roster_view()
