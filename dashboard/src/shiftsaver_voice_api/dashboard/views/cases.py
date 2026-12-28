from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardAPIError,
)
from shiftsaver_voice_api.dashboard.views.case_detail import render_case_detail
from shiftsaver_voice_api.dashboard.views import format_timestamp
from shiftsaver_voice_api.schemas.coverage import CoverageCaseSummary

CASE_STATES = (
    "verifying",
    "needs_review",
    "searching",
    "offering",
    "filled",
    "escalated",
)


def display_case_rows(
    cases: list[CoverageCaseSummary], timezone_name: str
) -> list[dict[str, str]]:
    return [
        {
            "Case ID": case.case_id,
            "Source": case.source,
            "Staff ID": case.staff_id or "Unavailable",
            "Shift ID": case.shift_id or "Unavailable",
            "State": case.state,
            "Confirmed absence": (
                "Yes" if case.has_confirmed_call_off else "No"
            ),
            "Escalation required": (
                "Yes" if case.escalation_required else "No"
            ),
            f"Opened ({timezone_name})": format_timestamp(
                case.opened_at, timezone_name
            ),
            f"Updated ({timezone_name})": format_timestamp(
                case.updated_at, timezone_name
            ),
        }
        for case in cases
    ]


def opened_at_filters(
    date_range: date | tuple[date | None, ...] | None,
    timezone_name: str,
) -> tuple[datetime | None, datetime | None]:
    if date_range is None or date_range == ():
        return None, None
    if isinstance(date_range, date):
        start_date = end_date = date_range
    else:
        dates = [value for value in date_range if value is not None]
        if not dates:
            return None, None
        start_date, end_date = dates[0], dates[-1]

    local_timezone = ZoneInfo(timezone_name)
    start = datetime.combine(start_date, time.min, tzinfo=local_timezone)
    end = datetime.combine(end_date, time.max, tzinfo=local_timezone)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def render_cases_view(
    st,
    api_client: DashboardAPIClient,
    timezone_name: str,
) -> None:
    st.subheader("Coverage cases")
    states = st.multiselect("Case states", options=CASE_STATES)
    date_range = st.date_input(
        "Opened date range",
        value=(),
        format="YYYY-MM-DD",
    )
    opened_from, opened_to = opened_at_filters(date_range, timezone_name)
    st.button("Refresh cases")

    try:
        response = api_client.list_coverage_cases(
            states=states or None,
            opened_from=opened_from,
            opened_to=opened_to,
        )
    except DashboardAPIError as error:
        st.error(str(error))
        return

    st.caption(
        f"Last loaded {format_timestamp(datetime.now(timezone.utc), timezone_name)}"
        f" ({timezone_name})"
    )
    st.metric("Coverage interactions", response.total)
    rows = display_case_rows(response.items, timezone_name)
    st.dataframe(rows, hide_index=True, width="stretch")
    if response.items:
        selected_case_id = st.selectbox(
            "Inspect case",
            options=[case.case_id for case in response.items],
        )
        if selected_case_id:
            render_case_detail(
                st,
                api_client,
                selected_case_id,
                timezone_name,
            )
