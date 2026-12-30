"""Supervisor dashboard. Reads everything from the FastAPI backend.

Run:  streamlit run dashboard/app.py
"""
import base64
import html
import os
import re
from pathlib import Path
from datetime import date, datetime, timedelta

import httpx
import pandas as pd
import streamlit as st

API = os.getenv("SHIFTSAVER_API", "http://127.0.0.1:8000")

ASSETS = Path(__file__).parent / "assets"
LOGO_B64 = base64.b64encode((ASSETS / "logo_icon.png").read_bytes()).decode()

st.set_page_config(page_title="ShiftSaver Voice | Operations Console",
                   page_icon=str(ASSETS / "logo_icon.png"), layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root {
  --navy: #0f2a43; --navy-2: #16395b; --accent: #1d4ed8; --ink: #0f172a; --muted: #64748b;
  --line: #e2e8f0; --bg: #f1f5f9; --card: #ffffff;
  --ok: #15803d; --ok-bg: #dcfce7; --warn: #b45309; --warn-bg: #fef3c7; --bad: #b91c1c; --bad-bg: #fee2e2;
}
html, body, [class*="css"], .stMarkdown, button, input { font-family: 'Inter', system-ui, sans-serif !important; }
.stApp { background: var(--bg); overflow-x: hidden; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; height: 0; overflow: visible; }
[data-testid="stSidebarCollapseButton"], [data-testid="stExpandSidebarButton"] { display: none !important; }
[data-testid="stSidebar"][data-collapsed="true"] { transform: none !important; margin-left: 0 !important; min-width: 200px !important; width: 200px !important; }
[data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"], [data-testid="stStatusWidget"] { display: none; }
.block-container { padding: 92px 2rem 3rem; max-width: 1440px; }

/* top bar */
.topbar {
  position: fixed; top: 0; left: 0; right: 0; height: 72px; z-index: 1000002; box-sizing: border-box;
  background: var(--navy); color: #fff; padding: 0 2rem;
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  border-bottom: 1px solid rgba(255,255,255,.08);
}
.brand { display: flex; align-items: center; gap: 12px; }
.brand .logo { height: 46px; width: 46px; border-radius: 10px; background: #fff; padding: 4px;
  object-fit: contain; box-shadow: 0 1px 3px rgba(0,0,0,.3); }
.brand .title { font-size: 1.05rem; font-weight: 600; line-height: 1.2; }
.brand .sub { font-size: .72rem; color: #94a3b8; letter-spacing: .06em; text-transform: uppercase; }
.status { font-size: .8rem; color: #cbd5e1; display: flex; align-items: center; gap: 8px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: #22c55e; animation: pulse 2s infinite; }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 rgba(34,197,94,.6);} 70% { box-shadow: 0 0 0 8px rgba(34,197,94,0);} 100% { box-shadow: 0 0 0 0 rgba(34,197,94,0);} }

/* KPI grid */
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 8px; }
.kpi { background: var(--card); border: 1px solid var(--line); border-left: 4px solid var(--accent);
  border-radius: 8px; padding: 16px 18px; }
.kpi.ok { border-left-color: var(--ok); } .kpi.warn { border-left-color: #d97706; } .kpi.neutral { border-left-color: #64748b; }
.kpi .label { font-size: .72rem; font-weight: 600; color: var(--muted); text-transform: uppercase; letter-spacing: .07em; }
.kpi .value { font-size: 1.9rem; font-weight: 700; color: var(--ink); margin-top: 4px; line-height: 1.1; }
.kpi.static { border-left-width: 1px; border-top: 4px solid var(--line); min-height: 104px; }
.kpi.static.ok { border-top-color: #5f9f7a; background: #f3f8f5; border-color: #d9e8df; }
.kpi.static.neutral { border-top-color: #64748b; background: #f8fafc; }
.kpi.static.info { border-top-color: #6b8fb8; background: #f3f6fa; border-color: #dbe4ef; }
.kpi.static.warn { border-top-color: #c79a5a; background: #faf6f0; border-color: #eadfcd; }
.kpi.static.violet { border-top-color: #8b82b5; background: #f6f5fa; border-color: #e1deee; }
.kpi.static.info .value { color: #3d5a80; } .kpi.static.ok .value { color: #3f7556; }
.kpi.static.warn .value { color: #8a6430; } .kpi.static.violet .value { color: #5b5285; }

/* clickable KPI tiles (st.button styled as cards) */
[class*="st-key-kpi_"] button {
  background: var(--card); border: 1px solid var(--line); border-top: 4px solid var(--tone, var(--accent));
  border-radius: 8px; min-height: 104px; width: 100%; padding: 14px 18px; text-align: left;
  display: flex; justify-content: flex-start; align-items: flex-start;
  box-shadow: 0 1px 2px rgba(15,23,42,.05);
  transition: transform .15s ease, box-shadow .2s ease, border-color .2s ease, background .2s ease;
}
[class*="st-key-kpi_"] button > div { width: 100%; display: block; text-align: left; }
[class*="st-key-kpi_"] button p { margin: 0; text-align: left; }
[class*="st-key-kpi_"] button p:first-child { font-size: .72rem; font-weight: 600; color: var(--muted);
  text-transform: uppercase; letter-spacing: .07em; }
[class*="st-key-kpi_"] button p:last-child { font-size: 1.9rem; font-weight: 700; color: var(--ink); line-height: 1.25; }
[class*="st-key-kpi_"] button:hover { transform: translateY(-2px); box-shadow: 0 6px 16px rgba(15,23,42,.12); border-color: var(--tone, var(--accent)); }
[class*="st-key-kpi_"] button:active { transform: scale(.96); box-shadow: none; }
[class*="st-key-kpi_"] button:focus:not(:active) { border-color: var(--tone, var(--accent)); }
[class*="st-key-kpi_"][class*="_on"] button {
  background: color-mix(in srgb, var(--tone, var(--accent)) 9%, white);
  border-color: var(--tone, var(--accent));
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--tone, var(--accent)) 25%, transparent);
  animation: kpi-pop .35s ease;
}
@keyframes kpi-pop { 0% { transform: scale(.94); } 60% { transform: scale(1.03); } 100% { transform: scale(1); } }
[class*="st-key-kpi_all"] { --tone: #1d4ed8; }
.st-key-co_filters { background: #cbd5e1; border: 1px solid #aebbcc; border-radius: 10px; }
.st-key-co_filters [data-baseweb="input"], .st-key-co_filters [data-baseweb="select"] > div,
.st-key-co_filters [data-testid="stPopover"] button { background: #dde4ed !important; border-color: #aebbcc !important; color: #1e293b !important; }
.st-key-co_filters input { background: transparent !important; color: #1e293b !important; }
.st-key-co_reset button, .st-key-co_reset button p { color: #334155 !important; background: transparent !important; }
.st-key-co_reset button:hover { background: #b9c5d6 !important; }
.st-key-co_filters [data-testid="stHorizontalBlock"] { flex-wrap: wrap; row-gap: .4rem; }
.st-key-co_filters [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] { min-width: 150px; }
.st-key-co_filters label, .st-key-co_filters label p, .st-key-co_filters [data-testid="stWidgetLabel"] p,
.st-key-co_filters [data-testid="stCheckbox"] p, .st-key-co_filters [data-testid="stMarkdownContainer"] p { color: #1e293b !important; }
[class*="st-key-kpi_filled"] { --tone: #16a34a; }
[class*="st-key-kpi_open"] { --tone: #d97706; }

/* section headings */
.section { font-size: .8rem; font-weight: 700; color: var(--navy); text-transform: uppercase; letter-spacing: .08em;
  margin: 1.4rem 0 .6rem; padding-bottom: 8px; border-bottom: 1px solid var(--line); }
.caption { color: var(--muted); font-size: .8rem; }

/* alerts */
.banner { border-radius: 8px; padding: 11px 14px; margin-bottom: 8px; font-size: .88rem; border: 1px solid; }
.banner.bad { background: var(--bad-bg); color: var(--bad); border-color: #fecaca; }
.banner.warn { background: var(--warn-bg); color: var(--warn); border-color: #fde68a; }
.banner.ok { background: var(--ok-bg); color: var(--ok); border-color: #bbf7d0; }
.banner b { font-weight: 600; }

/* badges */
.badge { display: inline-block; padding: 2px 10px; border-radius: 4px; font-size: .7rem; font-weight: 700; letter-spacing: .05em; }
.badge.filled { background: var(--ok-bg); color: var(--ok); }
.badge.open { background: var(--warn-bg); color: var(--warn); }
.badge.other { background: #e2e8f0; color: #334155; }

/* tabs */
.stTabs [data-baseweb="tab-list"] { gap: 4px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.stTabs [data-baseweb="tab"] { height: 44px; padding: 0 18px; font-weight: 600; color: var(--muted); }
.stTabs [aria-selected="true"] { color: var(--accent); }
.stTabs [data-baseweb="tab-highlight"] { background-color: var(--accent); }

/* containers */
[data-testid="stExpander"] { background: var(--card); border: 1px solid var(--line) !important; border-radius: 8px !important; box-shadow: none; }
[data-testid="stExpander"] summary { font-weight: 600; color: var(--ink); }
[class*="st-key-cost_filled_"] [data-testid="stExpander"] summary { background: #e4f1e8; border-radius: 7px 7px 0 0; }
[class*="st-key-cost_open_"] [data-testid="stExpander"] summary { background: #f6ecdc; border-radius: 7px 7px 0 0; }
[class*="st-key-call_in_"] [data-testid="stExpander"] summary { background: #e6edf5; border-radius: 7px 7px 0 0; }
[class*="st-key-call_out_"] [data-testid="stExpander"] summary { background: #ece9f5; border-radius: 7px 7px 0 0; }
[data-testid="stDataFrame"] { border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
[data-testid="stAlert"] { border-radius: 8px; }
.stButton > button { border-radius: 6px; font-weight: 600; background: var(--card); color: var(--accent);
  border: 1px solid var(--accent); transition: background .15s, color .15s; }
.stButton > button:hover { background: var(--accent); color: #fff; border-color: var(--accent); }
[data-baseweb="select"] > div { border-radius: 6px; }

/* weekly calendar */
.cal { display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 8px; }
.cal-day { background: var(--card); border: 1px solid var(--line); border-radius: 8px; min-height: 160px; overflow: hidden; }
.cal-day.today { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
.cal-head { background: #f8fafc; border-bottom: 1px solid var(--line); padding: 8px 10px; display: flex;
  flex-direction: column; align-items: center; gap: 2px; text-align: center; }
.cal-day.today .cal-head { background: var(--navy); color: #fff; }
.cal-head .dow { font-size: .7rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); }
.cal-head .dom { font-size: .85rem; font-weight: 600; color: var(--ink); }
.cal-day.today .dow, .cal-day.today .dom { color: #fff; }
.cal-body { padding: 6px; display: flex; flex-direction: column; gap: 6px; }
.cal-band { font-size: .62rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--muted); margin: 4px 2px 0; }
.chip { border-left: 3px solid var(--accent); background: #eff6ff; border-radius: 4px; padding: 4px 7px; font-size: .72rem; line-height: 1.3; }
.chip .who { font-weight: 600; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chip .meta { color: var(--muted); font-size: .66rem; }
.chip.u-Memory { border-left-color: #7c3aed; background: #f5f3ff; }
.chip.u-Assisted { border-left-color: #0d9488; background: #f0fdfa; }
.chip.u-Skilled { border-left-color: #1d4ed8; background: #eff6ff; }
.chip.open { border-left-color: #d97706; background: var(--warn-bg); }
.chip.open .who { color: var(--warn); }
.cal-empty { color: #94a3b8; font-size: .75rem; text-align: center; padding: 18px 0; }
.legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: .75rem; color: var(--muted); margin: 6px 0 12px; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }

/* sidebar menu */
[data-testid="stSidebar"] { background: var(--navy); border-right: 1px solid rgba(255,255,255,.08); }
[data-testid="stSidebar"] { width: 200px !important; min-width: 200px !important; max-width: 200px !important; }
[data-testid="stSidebar"] { top: 72px !important; height: calc(100vh - 72px) !important; }
[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { display: none; }
[data-testid="stSidebar"] [data-testid="stSidebarContent"], [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 0.5rem; }
.nav-label { font-size: .68rem; font-weight: 600; letter-spacing: .14em; text-transform: uppercase; color: #64748b; margin: 8px 8px 10px; }
[data-testid="stSidebar"] [role="radiogroup"] { gap: 2px; display: flex; flex-direction: column; align-items: stretch; width: 100%; }
[data-testid="stSidebar"] [role="radiogroup"] label { width: 100%; box-sizing: border-box; display: flex; align-items: center; padding: 11px 14px; border-radius: 6px; cursor: pointer;
  border-left: 3px solid transparent; transition: background .15s ease, border-color .15s ease; }
[data-testid="stSidebar"] [role="radiogroup"] label > div > div:first-child { display: none; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(148,163,184,.12); }
[data-testid="stSidebar"] [role="radiogroup"] label p, [data-testid="stSidebar"] [role="radiogroup"] label span { font-weight: 500; color: #cbd5e1; font-size: .92rem; }
[data-testid="stSidebar"] [role="radiogroup"] label:hover p, [data-testid="stSidebar"] [role="radiogroup"] label:hover span { color: #fff; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background: rgba(59,130,246,.16); border-left-color: #3b82f6; border-radius: 0 6px 6px 0; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p, [data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) span { color: #fff; font-weight: 600; }
.page-title { font-size: 1.15rem; font-weight: 700; color: var(--navy); margin: 4px 0 12px; }

/* responsive */
@media (max-width: 1200px) {
  .cal { gap: 4px; }
  .cal-head { padding: 6px; gap: 0; }
  .cal-head .dom { font-size: .72rem; }
  .cal-body { padding: 4px; gap: 4px; }
  .chip { padding: 3px 5px; font-size: .66rem; }
  .chip .meta { font-size: .58rem; white-space: normal; word-break: break-word; }
}
@media (max-width: 820px) { .cal { grid-template-columns: repeat(7, minmax(112px, 1fr)); overflow-x: auto; } }
@media (max-width: 992px) {
  .block-container { padding: 0 1rem 2rem; }
  .topbar { padding: 0 1rem; }
  .block-container { padding-top: 92px; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap; row-gap: 12px; }
  [data-testid="stColumn"] { min-width: 100% !important; flex: 1 1 100% !important; }
}
@media (max-width: 520px) {
  .kpi .value { font-size: 1.5rem; }
  .stTabs [data-baseweb="tab"] { padding: 0 10px; font-size: .85rem; }
}
</style>
<div class="topbar">
  <div class="brand">
    <img class="logo" alt="ShiftSaver Voice" src="data:image/png;base64,{LOGO_B64}">
    <div><div class="title">ShiftSaver Voice</div><div class="sub">Staffing Operations Dashboard</div></div>
  </div>
  <div class="status"><span class="dot"></span>Live &middot; refreshes every 3 seconds</div>
</div>
""".replace("{LOGO_B64}", LOGO_B64), unsafe_allow_html=True)

esc = html.escape

TRANSCRIPT_SPEAKER = re.compile(r"(?<!\w)(User|Agent):")


def transcript_markup(transcript):
    speakers = list(TRANSCRIPT_SPEAKER.finditer(transcript))
    parts = []
    if not speakers:
        parts.append(esc(transcript))
    else:
        if speakers[0].start():
            parts.append(esc(transcript[:speakers[0].start()]))
        for index, speaker in enumerate(speakers):
            end = speakers[index + 1].start() if index + 1 < len(speakers) else len(transcript)
            parts.append(
                '<div style="margin-bottom: 1em;">'
                f'<strong>{esc(speaker.group(0))}</strong><br>'
                f'{esc(transcript[speaker.end():end])}</div>'
            )

    return (
        '<div style="color: #000; white-space: pre-wrap; overflow-wrap: anywhere;">'
        f'{"".join(parts)}</div>'
    )


def fmt_dt(iso):
    """ISO timestamp -> MM-DD-YYYY HH:MM (blank-safe)."""
    try:
        return datetime.fromisoformat(iso).strftime("%m-%d-%Y %H:%M")
    except (TypeError, ValueError):
        return iso or "—"


def badge(status):
    cls = status if status in ("filled", "open") else "other"
    return f'<span class="badge {cls}">{esc(status.upper())}</span>'


def banner(kind, text):
    st.markdown(f'<div class="banner {kind}">{text}</div>', unsafe_allow_html=True)


def kpi(label, value, kind=""):
    return f'<div class="kpi {kind}"><div class="label">{label}</div><div class="value">{value}</div></div>'


def section(title):
    st.markdown(f'<div class="section">{esc(title)}</div>', unsafe_allow_html=True)


def shift_band(hour):
    return "Day" if 5 <= hour < 13 else "Evening" if 13 <= hour < 21 else "Night"


def render_schedule(shifts, name):
    """Monday-to-Sunday calendar; weeks are navigated with session state."""
    if "week_offset" not in st.session_state:
        st.session_state.week_offset = 0
    today = date.today()
    monday = today - timedelta(days=today.weekday()) + timedelta(weeks=st.session_state.week_offset)
    days = [monday + timedelta(days=i) for i in range(7)]

    nav_prev, nav_today, nav_next, title, unit_col = st.columns([1, 1, 1, 3, 2], vertical_alignment="bottom")
    if nav_prev.button("‹ Prev", key="wk_prev", width="stretch"):
        st.session_state.week_offset -= 1
        st.rerun(scope="fragment")
    if nav_today.button("Today", key="wk_today", width="stretch"):
        st.session_state.week_offset = 0
        st.rerun(scope="fragment")
    if nav_next.button("Next ›", key="wk_next", width="stretch"):
        st.session_state.week_offset += 1
        st.rerun(scope="fragment")
    title.markdown(f"#### {days[0]:%m-%d-%Y} – {days[-1]:%m-%d-%Y}")
    units = sorted({s["unit"] for s in shifts.values()})
    unit = unit_col.selectbox("Unit", ["All units"] + units, key="sched_unit")

    by_day = {d: [] for d in days}
    for s in shifts.values():
        d = date.fromisoformat(s["start"][:10])
        if d in by_day and unit in ("All units", s["unit"]):
            by_day[d].append(s)

    st.markdown('<div class="legend">'
                '<span><i style="background:#7c3aed"></i>Memory Care</span>'
                '<span><i style="background:#0d9488"></i>Assisted Living</span>'
                '<span><i style="background:#1d4ed8"></i>Skilled Nursing</span>'
                '<span><i style="background:#d97706"></i>Open / unassigned</span></div>', unsafe_allow_html=True)

    cols = []
    for d in days:
        items = sorted(by_day[d], key=lambda s: (s["start"], s["unit"]))
        body, last_band = [], None
        for s in items:
            band = shift_band(int(s["start"][11:13]))
            if band != last_band:
                body.append(f'<div class="cal-band">{band}</div>')
                last_band = band
            sid = s.get("assigned_staff_id")
            unassigned = not sid or s.get("status") == "open"
            who = "OPEN SHIFT" if unassigned else name(sid)
            cls = "open" if unassigned else f"u-{s['unit'].split()[0]}"
            body.append(f'<div class="chip {cls}"><div class="who">{esc(who)}</div>'
                        f'<div class="meta">{s["start"][11:16]}–{s["end"][11:16]} · {esc(s["role"])} · '
                        f'{esc(s["unit"])}</div></div>')
        if not body:
            body.append('<div class="cal-empty">No shifts</div>')
        cols.append(f'<div class="cal-day{" today" if d == today else ""}"><div class="cal-head">'
                    f'<span class="dow">{d:%a}</span><span class="dom">{d:%m/%d/%Y}</span></div>'
                    f'<div class="cal-body">{"".join(body)}</div></div>')
    st.markdown(f'<div class="cal">{"".join(cols)}</div>', unsafe_allow_html=True)
    st.caption(f"{sum(len(v) for v in by_day.values())} shifts this week")


def get(path):
    url = f"{API.rstrip('/')}{path}"
    try:
        response = httpx.get(url, timeout=5)
        response.raise_for_status()
    except httpx.RequestError:
        st.error(f"Cannot reach the backend at {API}. Is uvicorn running?")
        st.stop()
    except httpx.HTTPStatusError as exc:
        st.error(f"Backend returned HTTP {exc.response.status_code} for {path}. Check the backend logs.")
        st.stop()
    try:
        return response.json()
    except ValueError:
        st.error(f"Backend returned a non-JSON response for {path}. Check SHIFTSAVER_API and the backend logs.")
        st.stop()


NAV_KEYS = {"calloffs": ":material/assignment: Call-offs", "calls": ":material/call: Call transcripts",
            "sms": ":material/sms: Text messages", "roster": ":material/groups: Roster",
            "schedule": ":material/calendar_month: Schedule"}
NAV = list(NAV_KEYS.values())
st.sidebar.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
st.sidebar.radio("Navigation", NAV, key="nav", label_visibility="collapsed")


@st.fragment(run_every=3)  # refresh this part of the page every 3 seconds
def live():
    state = get("/api/state")
    staff = {s["id"]: s for s in get("/api/staff")}
    shifts = {s["id"]: s for s in get("/api/shifts")}
    name = lambda sid: f"{staff[sid]['first_name']} {staff[sid]['last_name']}" if sid in staff else "—"
    by_phone = {s["phone"]: f"{s['first_name']} {s['last_name']}" for s in staff.values()}

    for e in state["escalations"][-3:]:
        banner("bad", f"<b>Escalated to supervisor</b> &middot; {esc(e['reason'])} ({esc(fmt_dt(e['at']))})")
    for a in state.get("security_alerts", [])[-3:]:
        banner("warn", f"<b>Security alert</b> &middot; call {esc(a['call_id'])} from {esc(a['from_number'])} said: "
                       f"{esc(', '.join(a['phrases']))} (verification: {esc(str(a['verification']))})")
    for emp, lock in state.get("employee_locks", {}).items():
        c_a, c_b = st.columns([5, 1], vertical_alignment="center")
        with c_a:
            banner("bad", f"<b>Employee ID {esc(str(emp))} locked</b> &middot; {esc(lock['reason'])}")
        if c_b.button("Unlock", key=f"unlock_{emp}", width="stretch"):
            httpx.post(f"{API}/api/employees/{emp}/unlock", timeout=5)

    calloffs = list(state["calloffs"].values())
    filled = sum(c["status"] == "filled" for c in calloffs)
    open_ = sum(c["status"] == "open" for c in calloffs)
    rate = f"{round(100 * filled / len(calloffs))}%" if calloffs else "—"
    all_status = ["open", "filled", "escalated"]

    page = st.session_state.get("nav", NAV[0])
    sms = state.get("sms_outbox", [])
    static = lambda label, val, kind="neutral": kpi(label, val, kind).replace('class="kpi ', 'class="kpi static ')

    if page == NAV_KEYS["calloffs"]:
        k_cols = st.columns(5)
        k_cols[0].markdown(static("Total call-offs", len(calloffs), "info"), unsafe_allow_html=True)
        k_cols[1].markdown(static("Filled", filled, "ok"), unsafe_allow_html=True)
        k_cols[2].markdown(static("Open", open_, "warn"), unsafe_allow_html=True)
        k_cols[3].markdown(kpi("Fill rate", rate, "ok").replace('class="kpi ', 'class="kpi static '), unsafe_allow_html=True)
        k_cols[4].markdown(kpi("Outbound calls", len(state["offers"]), "violet").replace('class="kpi ', 'class="kpi static '),
                           unsafe_allow_html=True)

    elif page == NAV_KEYS["schedule"]:
        open_shifts = sum(not s.get("assigned_staff_id") or s.get("status") == "open" for s in shifts.values())
        cols = st.columns(3)
        cols[0].markdown(static("Total shifts", len(shifts), "info"), unsafe_allow_html=True)
        cols[1].markdown(static("Open shifts", open_shifts, "warn"), unsafe_allow_html=True)
        cols[2].markdown(static("Fill rate", rate, "ok"), unsafe_allow_html=True)
    elif page == NAV_KEYS["calls"]:
        calls_all = list(state["calls"].values())
        outb = sum(c.get("direction") == "outbound" for c in calls_all)
        cols = st.columns(3)
        cols[0].markdown(static("Total calls", len(calls_all), "info"), unsafe_allow_html=True)
        cols[1].markdown(static("Outbound", outb, "violet"), unsafe_allow_html=True)
        cols[2].markdown(static("Inbound", len(calls_all) - outb, "ok"), unsafe_allow_html=True)
    elif page == NAV_KEYS["sms"]:
        cols = st.columns(3)
        cols[0].markdown(static("Messages sent", len(sms), "info"), unsafe_allow_html=True)
        cols[1].markdown(static("Delivered", sum(m.get("status") in ("sent", "delivered") for m in sms), "ok"),
                         unsafe_allow_html=True)
        cols[2].markdown(static("Other status", sum(m.get("status") not in ("sent", "delivered") for m in sms), "warn"),
                         unsafe_allow_html=True)
    elif page == NAV_KEYS["roster"]:
        cols = st.columns(3)
        cols[0].markdown(static("Staff", len(staff), "info"), unsafe_allow_html=True)
        cols[1].markdown(static("Units", len({u for s in staff.values() for u in s["units"]}), "violet"), unsafe_allow_html=True)
        cols[2].markdown(static("Certifications", len({c for s in staff.values() for c in s.get("certifications", [])}), "ok"),
                         unsafe_allow_html=True)

    st.markdown(f'<div class="page-title">{esc(page.split(" ", 1)[1])}</div>', unsafe_allow_html=True)

    if page == NAV_KEYS["sms"]:
        if sms:
            sms_df = pd.DataFrame(sms)[["at", "to", "kind", "status", "body"]].iloc[::-1]
            sms_df["at"] = sms_df["at"].map(fmt_dt)
            sms_df = sms_df.rename(columns={"at": "Sent At", "to": "Recipient", "kind": "Message Type",
                                            "status": "Delivery Status", "body": "Message"})
            st.dataframe(sms_df, hide_index=True, width="stretch")
        else:
            st.info("No text messages sent yet.")

    if page == NAV_KEYS["schedule"]:
        render_schedule(shifts, name)

    if page == NAV_KEYS["calloffs"]:
        all_units = sorted({s["unit"] for s in shifts.values()})
        statuses = all_status
        def reset_filters():
            st.session_state.update(co_emp="", co_text="", co_range="All dates", co_from=None, co_to=None)
            for st_ in statuses:
                st.session_state[f"co_status_{st_}"] = True
            for u in all_units:
                st.session_state[f"co_unit_{u}"] = True

        n_units = sum(st.session_state.get(f"co_unit_{u}", True) for u in all_units)
        with st.container(border=True, key="co_filters"):
            f_emp, f_text, f_units, f_dates, _sp = st.columns([1.3, 1.5, 1.2, 1.5, 2.0], vertical_alignment="bottom")
            emp = f_emp.text_input("Employee", placeholder="Name", key="co_emp")
            text = f_text.text_input("Search", placeholder="Role, ID, reason…", key="co_text")
            with f_units.popover(f"Units ({n_units}/{len(all_units)})", width="stretch"):
                sel_units = [u for u in all_units if st.checkbox(u, value=True, key=f"co_unit_{u}")]
            range_opts = ["All dates", "Today", "Next 7 days", "Last 7 days", "This month", "Custom range"]
            rng = f_dates.selectbox("Shift date", range_opts, key="co_range")
            today = date.today()
            d_from = d_to = None
            if rng == "Today":
                d_from = d_to = today
            elif rng == "Next 7 days":
                d_from, d_to = today, today + timedelta(days=7)
            elif rng == "Last 7 days":
                d_from, d_to = today - timedelta(days=7), today
            elif rng == "This month":
                d_from = today.replace(day=1)
                d_to = (d_from + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            elif rng == "Custom range":
                c_from, c_to, _ = st.columns([1.5, 1.5, 4])
                d_from = c_from.date_input("From", value=None, key="co_from", format="MM/DD/YYYY")
                d_to = c_to.date_input("To", value=None, key="co_to", format="MM/DD/YYYY")
            st_area, rst_area = st.columns([5, 1.2], vertical_alignment="center")
            with st_area.container(horizontal=True, horizontal_alignment="left", vertical_alignment="center", gap="small"):
                st.markdown("**Status**")
                sel_status = [x for x in statuses if st.checkbox(x.title(), value=True, key=f"co_status_{x}")]
            rst_area.button("Reset filter", icon=":material/filter_alt_off:", on_click=reset_filters,
                            key="co_reset", type="tertiary", width="stretch")

        def keep(co):
            sh = shifts.get(co["shift_id"], {})
            if sh.get("unit") not in sel_units or co["status"] not in sel_status:
                return False
            day = sh.get("start", "")[:10]
            if d_from and day < d_from.isoformat():
                return False
            if d_to and day > d_to.isoformat():
                return False
            if emp and emp.lower() not in f"{name(co['called_off_by'])} {name(co['filled_by'])}".lower():
                return False
            if text:
                hay = " ".join([co["id"], sh.get("role", ""), sh.get("unit", ""),
                                " ".join(c["reason"] for c in co["ranked"]),
                                " ".join(e.get("reason", "") for e in co["excluded"])]).lower()
                if text.lower() not in hay:
                    return False
            return True

        shown = [c for c in calloffs if keep(c)]
        info_col, exp_col, col_col = st.columns([6, 1.2, 1.2], vertical_alignment="center")
        info_col.caption(f"Showing {len(shown)} of {len(calloffs)} call-offs")
        expand_all = st.session_state.setdefault("co_expand", False)
        exp_col.button("Expand all", key="co_expand_all", width="stretch",
                       on_click=lambda: st.session_state.update(co_expand=True))
        col_col.button("Collapse all", key="co_collapse_all", width="stretch",
                       on_click=lambda: st.session_state.update(co_expand=False))
        if not calloffs:
            st.info("No call-offs yet")
        elif not shown:
            st.info("No call-offs match the current filters.")
        for co in sorted(shown, key=lambda c: c["logged_at"], reverse=True):
            sh = shifts.get(co["shift_id"], {})
            with st.container(key=f"cost_{co['status']}_{co['shift_id']}"), \
                 st.expander(f"{sh.get('unit')} · {fmt_dt(sh.get('start', ''))} · "
                             f"called off by {name(co['called_off_by'])} · {co['status'].upper()}", expanded=expand_all):
                st.markdown(badge(co["status"]), unsafe_allow_html=True)
                if co["filled_by"]:
                    banner("ok", f"<b>Booked</b> &middot; {esc(name(co['filled_by']))}")
                left, right = st.columns(2)
                left.markdown("**Ranked candidates**")
                left.dataframe(pd.DataFrame([{"#": i + 1, "Name": c["name"], "Score": c["score"], "Why": c["reason"]}
                                             for i, c in enumerate(co["ranked"])]),
                               hide_index=True, width="stretch")
                right.markdown("**Excluded**")
                right.dataframe(pd.DataFrame(co["excluded"])[["name", "reason"]].rename(
                                    columns={"name": "Name", "reason": "Reason Excluded"}) if co["excluded"] else pd.DataFrame(),
                                hide_index=True, width="stretch")
                offers = [state["offers"][c] for c in co["offer_call_ids"]]
                st.markdown("**Outbound calls**")
                if offers:
                    off_df = pd.DataFrame(offers)[["rank", "name", "outcome", "detail", "placed_at", "call_id"]]
                    off_df["placed_at"] = off_df["placed_at"].map(fmt_dt)
                    off_df = off_df.rename(columns={"rank": "Rank", "name": "Employee", "outcome": "Outcome",
                                                    "detail": "Details", "placed_at": "Placed At", "call_id": "Call ID"})
                    st.dataframe(off_df, hide_index=True, width="stretch")
                if co["status"] == "open" and st.button("Move on to next candidate", key=f"adv_{co['id']}"):
                    httpx.post(f"{API}/api/calloffs/{co['id']}/advance", timeout=10)

    if page == NAV_KEYS["calls"]:
        call_q = st.text_input("Call ID", placeholder="Filter by call ID (full or partial)", key="call_q").strip().lower()
        calls = [c for c in state["calls"].values() if call_q in c["call_id"].lower()]
        st.caption(f"Showing {len(calls)} of {len(state['calls'])} calls")
        if not state["calls"]:
            st.info("No calls recorded yet.")
        elif not calls:
            st.info("No calls match that call ID.")
        for call in sorted(calls, key=lambda c: c.get("start_timestamp") or 0, reverse=True):
            outbound = call.get("direction") == "outbound"
            who = name(call.get("staff_id", ""))
            if who == "—":
                who = by_phone.get(call.get("from_number"), call.get("from_number") or "Unknown caller")
            ts = call.get("start_timestamp")
            when = datetime.fromtimestamp(int(ts) / 1000).strftime("%m-%d-%Y %H:%M") if ts else "—"
            outcome = (call.get("disconnection_reason") or call.get("call_status") or "").replace("_", " ")
            label = f"{'Outbound to' if outbound else 'Inbound from'} {who} · {when} · {outcome} · {call['call_id']}"
            with st.container(key=f"call_{'out' if outbound else 'in'}_{call['call_id']}"), st.expander(label):
                st.caption(f"Call ID: {call['call_id']}  ·  Voicemail: {call.get('in_voicemail')}")
                if call.get("summary"):
                    st.write(call["summary"])
                transcript = call.get("transcript") or "(no transcript yet)"
                st.markdown(transcript_markup(transcript), unsafe_allow_html=True)

    if page == NAV_KEYS["roster"]:
        roster = pd.DataFrame(list(staff.values()))
        units = sorted({u for us in roster["units"] for u in us})
        f1, f2 = st.columns([1, 2])
        unit = f1.selectbox("Unit", ["All"] + units, key="roster_unit")
        query = f2.text_input("Search", placeholder="Name, role or certification", key="roster_q")
        if unit != "All":
            roster = roster[roster["units"].apply(lambda us: unit in us)]
        if query:
            blob = roster.astype(str).agg(" ".join, axis=1).str.lower()
            roster = roster[blob.str.contains(query.lower(), regex=False)]
        st.caption(f"{len(roster)} staff")
        st.dataframe(
            roster[["id", "first_name", "last_name", "role", "certifications", "units", "status", "notes"]].rename(
                columns={"id": "Employee ID", "first_name": "First Name", "last_name": "Last Name", "role": "Role",
                         "certifications": "Certifications", "units": "Units", "status": "Status", "notes": "Notes"}),
            hide_index=True, width="stretch")


live()
