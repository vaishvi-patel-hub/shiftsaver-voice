"""
Unified Dashboard with Extended Menu
Includes Overview, Schedule, Roster, Call-offs, Outbound Calls, Shift Status
No backend required - loads from JSON files directly
"""
import sys
from pathlib import Path as PathlibPath
from datetime import date, timedelta

import pandas as pd
import streamlit as st

# Add project root to path
PROJECT_ROOT = PathlibPath(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dashboard.data_loader import get_data
from dashboard.views.schedule import render_schedule_view
from dashboard.views.roster import render_roster_view

# Configure page
st.set_page_config(
    page_title="ShiftSaver Voice | Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
/* Main styling */
[data-testid="stSidebar"] {
    background: linear-gradient(135deg, #0f2a43 0%, #16395b 100%);
}

[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    padding-top: 2rem;
}

/* Navigation styling */
.nav-title {
    color: #cbd5e1;
    font-size: 0.75rem;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin: 1.5rem 1rem 0.75rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 0.5rem;
}

[data-testid="stSidebar"] [role="radiogroup"] label {
    padding: 0.75rem 1rem;
    border-radius: 0.5rem;
    transition: all 0.2s ease;
    color: #cbd5e1;
}

[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: rgba(148, 163, 184, 0.12);
    color: #fff;
}

[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: rgba(59, 130, 246, 0.16);
    color: #fff;
    border-left: 3px solid #3b82f6;
}

/* Sidebar footer */
.sidebar-footer {
    margin-top: 2rem;
    padding-top: 1rem;
    border-top: 1px solid rgba(255, 255, 255, 0.1);
    color: #94a3b8;
    font-size: 0.75rem;
    text-align: center;
}

/* Main content */
.main-container {
    padding-top: 1rem;
}

/* Headers */
h1 {
    color: #0f172a;
    margin-bottom: 1.5rem;
}

h2 {
    color: #1e293b;
    margin-top: 1.5rem;
    margin-bottom: 1rem;
}

/* Stats container */
.stats-row {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 2rem;
}

/* KPI cards */
.kpi-card {
    background: white;
    border: 1px solid #e2e8f0;
    border-left: 4px solid #1d4ed8;
    border-radius: 0.5rem;
    padding: 1.5rem;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.kpi-card.ok {
    border-left-color: #15803d;
}

.kpi-card.warn {
    border-left-color: #b45309;
}

.kpi-card.bad {
    border-left-color: #b91c1c;
}

.kpi-label {
    font-size: 0.75rem;
    font-weight: 600;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.kpi-value {
    font-size: 2rem;
    font-weight: 700;
    color: #0f172a;
    margin-top: 0.5rem;
}

.kpi-subtext {
    font-size: 0.875rem;
    color: #64748b;
    margin-top: 0.25rem;
}

/* Alert styling */
[data-testid="stAlert"] {
    border-radius: 0.5rem;
}

/* Button styling */
.stButton > button {
    border-radius: 0.5rem;
    font-weight: 500;
    transition: all 0.2s ease;
}

.stButton > button:hover {
    transform: translateY(-2px);
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

/* Expander styling */
[data-testid="stExpander"] {
    border: 1px solid #e2e8f0;
    border-radius: 0.5rem;
    background: #ffffff;
}

[data-testid="stExpander"] summary {
    font-weight: 600;
    color: #1e293b;
    padding: 0.75rem;
}

/* Divider */
hr {
    margin: 1.5rem 0;
    border: 1px solid #e2e8f0;
}

/* Table styling */
[data-testid="stDataFrame"] {
    border-radius: 0.5rem;
    overflow: hidden;
}
</style>
""", unsafe_allow_html=True)

def render_overview():
    """Render the Overview page with key statistics."""
    st.title("📊 Overview")
    
    try:
        from dashboard.transforms import transform_shifts_for_schedule
        shifts_df, staff_df = get_data(PROJECT_ROOT / "data" / "shifts.json", PROJECT_ROOT / "data" / "staff.json")
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return
    
    # Calculate statistics
    total_shifts = len(display_shifts)
    assigned_shifts = len([s for s in display_shifts if s["is_assigned"]])
    unassigned_shifts = len([s for s in display_shifts if not s["is_assigned"]])
    total_staff = len(staff_df[staff_df["status"] == "active"])
    
    # Calculate hours
    total_hours = sum(s["duration_hours"] for s in display_shifts)
    
    # Calculate fill rate
    fill_rate = round((assigned_shifts / total_shifts * 100) if total_shifts > 0 else 0)
    
    # Display KPI cards
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Total Shifts</div>
            <div class="kpi-value">{total_shifts}</div>
            <div class="kpi-subtext">This week</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown(f"""
        <div class="kpi-card ok">
            <div class="kpi-label">Assigned</div>
            <div class="kpi-value">{assigned_shifts}</div>
            <div class="kpi-subtext">{fill_rate}% coverage</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown(f"""
        <div class="kpi-card warn">
            <div class="kpi-label">Unassigned</div>
            <div class="kpi-value">{unassigned_shifts}</div>
            <div class="kpi-subtext">Need coverage</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col4:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Active Staff</div>
            <div class="kpi-value">{total_staff}</div>
            <div class="kpi-subtext">Available</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.divider()
    
    # Additional stats
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Total Hours</div>
            <div class="kpi-value">{total_hours:.1f}h</div>
            <div class="kpi-subtext">All shifts</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        avg_shift_hours = total_hours / total_shifts if total_shifts > 0 else 0
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Avg Shift</div>
            <div class="kpi-value">{avg_shift_hours:.1f}h</div>
            <div class="kpi-subtext">Per shift</div>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        units = set(s["unit"] for s in display_shifts)
        st.markdown(f"""
        <div class="kpi-card">
            <div class="kpi-label">Units</div>
            <div class="kpi-value">{len(units)}</div>
            <div class="kpi-subtext">Covered</div>
        </div>
        """, unsafe_allow_html=True)
    
    st.divider()
    
    # Units breakdown
    st.subheader("📍 Units Breakdown")
    units_data = {}
    for shift in display_shifts:
        unit = shift["unit"]
        if unit not in units_data:
            units_data[unit] = {"total": 0, "assigned": 0}
        units_data[unit]["total"] += 1
        if shift["is_assigned"]:
            units_data[unit]["assigned"] += 1
    
    units_df = pd.DataFrame([
        {
            "Unit": unit,
            "Total": data["total"],
            "Assigned": data["assigned"],
            "Unassigned": data["total"] - data["assigned"],
            "Coverage %": round((data["assigned"] / data["total"] * 100), 1) if data["total"] > 0 else 0
        }
        for unit, data in units_data.items()
    ])
    
    st.dataframe(units_df, use_container_width=True, hide_index=True)


def render_shift_status():
    """Render Shift Status page."""
    st.title("📋 Shift Status")
    
    try:
        from dashboard.transforms import transform_shifts_for_schedule
        shifts_df, staff_df = get_data(PROJECT_ROOT / "data" / "shifts.json", PROJECT_ROOT / "data" / "staff.json")
        display_shifts = transform_shifts_for_schedule(shifts_df, staff_df)
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        return
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        status_filter = st.selectbox("Status", ["All", "Assigned", "Unassigned"])
    
    units_list = sorted(set(s["unit"] for s in display_shifts))
    with col2:
        unit_filter = st.selectbox("Unit", ["All"] + units_list)
    
    with col3:
        sort_by = st.selectbox("Sort By", ["Date", "Time", "Duration", "Unit"])
    
    # Filter data
    filtered_shifts = display_shifts.copy()
    
    if status_filter == "Assigned":
        filtered_shifts = [s for s in filtered_shifts if s["is_assigned"]]
    elif status_filter == "Unassigned":
        filtered_shifts = [s for s in filtered_shifts if not s["is_assigned"]]
    
    if unit_filter != "All":
        filtered_shifts = [s for s in filtered_shifts if s["unit"] == unit_filter]
    
    # Sort
    if sort_by == "Date":
        filtered_shifts = sorted(filtered_shifts, key=lambda s: s["shift_date"])
    elif sort_by == "Time":
        filtered_shifts = sorted(filtered_shifts, key=lambda s: s["start_time"])
    elif sort_by == "Duration":
        filtered_shifts = sorted(filtered_shifts, key=lambda s: s["duration_hours"], reverse=True)
    elif sort_by == "Unit":
        filtered_shifts = sorted(filtered_shifts, key=lambda s: s["unit"])
    
    # Display table
    table_data = []
    for shift in filtered_shifts:
        table_data.append({
            "Shift ID": shift["shift_id"],
            "Date": shift["shift_date"].strftime("%Y-%m-%d"),
            "Start": shift["start_time"],
            "End": shift["end_time"],
            "Hours": f"{shift['duration_hours']:.1f}h",
            "Unit": shift["unit"],
            "Role": shift["role"],
            "Caretaker": shift["caretaker_name"],
            "Status": "✅ Assigned" if shift["is_assigned"] else "❌ Unassigned"
        })
    
    if table_data:
        st.dataframe(
            pd.DataFrame(table_data),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No shifts found matching the selected filters.")
    
    st.caption(f"Showing {len(filtered_shifts)} of {len(display_shifts)} shifts")


def render_calloffs():
    """Render Call-offs page."""
    st.title("📞 Call-offs")
    
    st.info("""
    **Call-off Management** (Placeholder)
    
    This feature tracks staff call-offs and helps manage coverage gaps.
    
    Features coming soon:
    - Log new call-offs
    - Track call-off history
    - Automatic re-assignment suggestions
    - Staff availability updates
    """)


def render_outbound_calls():
    """Render Outbound Calls page."""
    st.title("☎️ Outbound Calls")
    
    st.info("""
    **Outbound Calls** (Placeholder)
    
    This feature tracks calls made to staff for shift coverage.
    
    Features coming soon:
    - Call history and status
    - Connect/no-answer tracking
    - Call notes and details
    - Staff response times
    - Acceptance rates
    """)


# Sidebar navigation
with st.sidebar:
    st.markdown('<div style="text-align: center; margin-bottom: 2rem;"><h2 style="color: #fff; margin: 0;">📊 ShiftSaver</h2><p style="color: #94a3b8; margin: 0; font-size: 0.85rem;">Staffing Dashboard</p></div>', unsafe_allow_html=True)
    
    st.markdown('<div class="nav-title">Main Menu</div>', unsafe_allow_html=True)
    
    page = st.radio(
        "Select View:",
        ["📊 Overview", "📅 Schedule", "👥 Roster", "📋 Shift Status", "📞 Call-offs", "☎️ Outbound Calls"],
        label_visibility="collapsed"
    )
    
    st.markdown('---')
    
    st.markdown('<div class="nav-title">Quick Stats</div>', unsafe_allow_html=True)
    
    try:
        shifts_df, staff_df = get_data(PROJECT_ROOT / "data" / "shifts.json", PROJECT_ROOT / "data" / "staff.json")
        assigned = len(shifts_df[shifts_df["assigned_staff_id"].notna()])
        total = len(shifts_df)
        st.metric("Coverage", f"{round(assigned/total*100) if total > 0 else 0}%")
        st.metric("Active Staff", len(staff_df[staff_df["status"] == "active"]))
    except:
        st.caption("Unable to load stats")
    
    st.markdown('---')
    st.markdown('<div class="sidebar-footer">v1.0 • No Backend • JSON Data</div>', unsafe_allow_html=True)

# Main content
st.markdown('<div class="main-container">', unsafe_allow_html=True)

if page == "📊 Overview":
    render_overview()
elif page == "📅 Schedule":
    render_schedule_view()
elif page == "👥 Roster":
    render_roster_view()
elif page == "📋 Shift Status":
    render_shift_status()
elif page == "📞 Call-offs":
    render_calloffs()
elif page == "☎️ Outbound Calls":
    render_outbound_calls()

st.markdown('</div>', unsafe_allow_html=True)
