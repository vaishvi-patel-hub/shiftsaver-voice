
"""Caretaker Roster View for displaying staff assignments and workload.

Displays a consolidated roster showing each caretaker's assigned shifts
and total hours worked for the selected date range and unit.
"""

from datetime import date, datetime, timedelta
from typing import Dict
import sys
from pathlib import Path as PathlibPath

import pandas as pd
import streamlit as st

# Add project root to path for imports
PROJECT_ROOT = PathlibPath(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import get_data
from dashboard.transforms import (
    transform_staff_for_roster,
    get_caretaker_shifts,
    get_caretaker_hours
)

DATA_DIR = PROJECT_ROOT / "data"


def filter_shifts(
    shifts_df: pd.DataFrame,
    start_date: date,
    end_date: date,
    unit_filter=None
) -> pd.DataFrame:
    """Filter shifts by selected date range and unit."""

    filtered_df = shifts_df.copy()

    if "shift_date" not in filtered_df.columns:
        raise ValueError("The shifts data does not contain a shift_date column.")

    # Convert shift dates for reliable comparison
    shift_dates = pd.to_datetime(
        filtered_df["shift_date"],
        errors="coerce"
    ).dt.date

    # Apply date range filter
    date_mask = (
        (shift_dates >= start_date) &
        (shift_dates <= end_date)
    )

    filtered_df = filtered_df[date_mask].copy()

    # Apply unit filter
    if unit_filter is not None:
        if "unit" not in filtered_df.columns:
            raise ValueError("The shifts data does not contain a unit column.")

        filtered_df = filtered_df[
            filtered_df["unit"].astype(str) == str(unit_filter)
        ].copy()

    return filtered_df


def format_caretaker_summary(
    caretaker: Dict,
    shifts_df: pd.DataFrame,
    start_date: date,
    end_date: date
) -> Dict:
    """Format caretaker information using filtered shift data."""

    total_hours = get_caretaker_hours(
        caretaker["staff_id"],
        shifts_df,
        start_date,
        end_date
    )

    return {
        "id": caretaker["staff_id"],
        "name": caretaker["full_name"],
        "role": caretaker["role"],
        "total_hours": f"{total_hours:.1f}h",
        "total_hours_numeric": total_hours,
        "certifications": ", ".join(caretaker["certifications"]),
        "units": ", ".join(caretaker["units"]),
        "acuity": (
            f"Level {caretaker['acuity_level']}"
            if caretaker["acuity_level"]
            else "N/A"
        )
    }


def render_roster_view():
    """Render the Caretaker Roster View."""

    st.set_page_config(
        page_title="Caretaker Roster | ShiftSaver",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.title("👥 Caretaker Roster")

    # Load data
    try:
        shifts_df, staff_df = get_data(
            DATA_DIR / "shifts.json",
            DATA_DIR / "staff.json"
        )

    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return

    # Sidebar controls
    with st.sidebar:

        st.header("Filters & Options")

        # Date range filter
        st.subheader("Date Range")

        date_option = st.radio(
            "View period",
            ["This week", "This month", "Custom"]
        )

        today = date.today()

        if date_option == "This week":

            week_start = today - timedelta(days=today.weekday())

            start_date = week_start
            end_date = week_start + timedelta(days=6)

        elif date_option == "This month":

            start_date = date(today.year, today.month, 1)

            if today.month == 12:
                end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)

        else:

            col1, col2 = st.columns(2)

            with col1:
                start_date = st.date_input(
                    "Start date",
                    value=today - timedelta(days=7)
                )

            with col2:
                end_date = st.date_input(
                    "End date",
                    value=today
                )

        if start_date > end_date:
            st.error("Start date cannot be after end date.")
            return

        st.write(
            f"**Period:** {start_date.strftime('%b %d')} - "
            f"{end_date.strftime('%b %d, %Y')}"
        )

        # Unit filter
        st.subheader("Filters")

        if "unit" in shifts_df.columns:

            available_units = sorted(
                shifts_df["unit"].dropna().astype(str).unique().tolist()
            )

            units = ["All"] + available_units

        else:
            units = ["All"]

        selected_unit = st.selectbox(
            "Unit",
            units,
            index=0
        )

        unit_filter = (
            None if selected_unit == "All"
            else selected_unit
        )

        # Sort option
        sort_by = st.radio(
            "Sort by",
            ["Name", "Total Hours"]
        )

        # Refresh
        if st.button("🔄 Refresh Data"):
            st.cache_data.clear()
            st.rerun()

    # Apply selected filters to shifts
    try:

        filtered_shifts_df = filter_shifts(
            shifts_df,
            start_date,
            end_date,
            unit_filter
        )

    except Exception as e:
        st.error(f"Unable to filter shifts: {e}")
        return

    # Get active caretakers
    roster = transform_staff_for_roster(staff_df)

    if not roster:
        st.warning("No active caretakers in roster.")
        return

    # Generate summaries using filtered shift data
    summaries = [
        format_caretaker_summary(
            caretaker,
            filtered_shifts_df,
            start_date,
            end_date
        )
        for caretaker in roster
    ]

    # Sort
    if sort_by == "Total Hours":

        summaries.sort(
            key=lambda x: x["total_hours_numeric"],
            reverse=True
        )

    else:

        summaries.sort(
            key=lambda x: x["name"].lower()
        )

    # Display active staff
    st.write(f"**Active Staff:** {len(summaries)} caretakers")

    # Summary statistics
    col1, col2, col3, col4 = st.columns(4)

    total_hours_all = sum(
        s["total_hours_numeric"] for s in summaries
    )

    with col1:
        st.metric("Total Caretakers", len(summaries))

    with col2:
        avg_hours = (
            total_hours_all / len(summaries)
            if summaries else 0
        )

        st.metric(
            "Avg Hours per Caretaker",
            f"{avg_hours:.1f}h"
        )

    with col3:
        st.metric(
            "Total Hours",
            f"{total_hours_all:.1f}h"
        )

    with col4:

        if "assigned_staff_id" in filtered_shifts_df.columns:

            assigned_shifts = filtered_shifts_df[
                filtered_shifts_df["assigned_staff_id"].notna()
            ]

        else:
            assigned_shifts = filtered_shifts_df.iloc[0:0]

        st.metric(
            "Total Assigned Shifts",
            len(assigned_shifts)
        )

    st.divider()

    # Display each caretaker
    for summary in summaries:

        caretaker_id = summary["id"]

        with st.container():

            with st.expander(
                f"👤 {summary['name']} ({summary['role']}) "
                f"- {summary['total_hours']}",
                expanded=False
            ):

                # Summary information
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

                    st.write("**Certifications:**")

                    if summary["certifications"]:

                        for cert in summary["certifications"].split(", "):
                            st.write(f"• {cert}")

                    else:
                        st.write("*No certifications*")

                with col2:

                    st.write("**Authorized Units:**")

                    if summary["units"]:

                        for unit in summary["units"].split(", "):
                            st.write(f"• {unit}")

                    else:
                        st.write("*No units*")

                st.divider()

                # Assigned shifts
                st.subheader(
                    f"Assigned Shifts: "
                    f"{start_date.strftime('%b %d')} - "
                    f"{end_date.strftime('%b %d')}"
                )

                shifts = get_caretaker_shifts(
                    caretaker_id,
                    filtered_shifts_df,
                    start_date,
                    end_date,
                    staff_df=staff_df
                )

                if not shifts:

                    st.info("No shifts assigned in this period.")

                else:

                    # Group shifts by actual date
                    shifts_by_date = {}

                    for shift in shifts:

                        shift_date = shift["shift_date"]

                        if isinstance(shift_date, str):
                            shift_date = pd.to_datetime(shift_date).date()

                        elif isinstance(shift_date, datetime):
                            shift_date = shift_date.date()

                        shifts_by_date.setdefault(
                            shift_date, []
                        ).append(shift)

                    # Display shifts chronologically
                    for date_key in sorted(shifts_by_date):

                        st.write(
                            f"**{date_key.strftime('%A, %b %d')}**"
                        )

                        day_shifts = shifts_by_date[date_key]

                        day_hours = sum(
                            s["duration_hours"] for s in day_shifts
                        )

                        cols = st.columns([2, 1, 1, 1, 1])

                        headers = [
                            "Time",
                            "Unit",
                            "Role",
                            "Duration",
                            "Acuity"
                        ]

                        for col, header in zip(cols, headers):
                            with col:
                                st.write(f"**{header}**")

                        for shift in day_shifts:

                            cols = st.columns([2, 1, 1, 1, 1])

                            with cols[0]:
                                st.write(
                                    f"{shift['start_time']} - "
                                    f"{shift['end_time']}"
                                )

                            with cols[1]:
                                st.write(shift["unit"])

                            with cols[2]:
                                st.write(shift["role"])

                            with cols[3]:
                                st.write(
                                    f"{shift['duration_hours']:.1f}h"
                                )

                            with cols[4]:
                                st.write(
                                    f"Level {shift['acuity']}"
                                )

                        st.write(
                            f"**Daily Total: {day_hours:.1f} hours**"
                        )

                        st.divider()

                # Period total
                period_hours = get_caretaker_hours(
                    caretaker_id,
                    filtered_shifts_df,
                    start_date,
                    end_date
                )

                st.write(
                    f"**Period Total: {period_hours:.1f} hours**"
                )


if __name__ == "__main__":
    render_roster_view()
