from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardAPIError,
)
from shiftsaver_voice_api.dashboard.views import format_timestamp
from shiftsaver_voice_api.schemas.coverage import CallOffSummary


def display_call_off_rows(
    call_offs: list[CallOffSummary], timezone_name: str
) -> list[dict[str, str]]:
    return [
        {
            "CallOff ID": call_off.call_off_id,
            "Case ID": call_off.case_id,
            "Staff ID": call_off.staff_id,
            "Shift ID": call_off.shift_id,
            "Reason category": call_off.reason_category or "Not specified",
            f"Confirmed ({timezone_name})": format_timestamp(
                call_off.confirmed_at, timezone_name
            ),
        }
        for call_off in call_offs
    ]


def _confirmed_range(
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
    zone = ZoneInfo(timezone_name)
    start = datetime.combine(start_date, time.min, tzinfo=zone)
    end = datetime.combine(end_date, time.max, tzinfo=zone)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def render_call_offs_view(
    st,
    api_client: DashboardAPIClient,
    timezone_name: str,
) -> None:
    st.subheader("Confirmed call-offs")
    date_range = st.date_input(
        "Confirmation date range",
        value=(),
        format="YYYY-MM-DD",
        key="calloff-date-range",
    )
    confirmed_from, confirmed_to = _confirmed_range(date_range, timezone_name)
    st.button("Refresh confirmed call-offs")

    try:
        response = api_client.list_call_offs(
            confirmed_from=confirmed_from,
            confirmed_to=confirmed_to,
        )
    except DashboardAPIError as error:
        st.error(str(error))
        return

    st.caption(
        f"Last loaded {format_timestamp(datetime.now(timezone.utc), timezone_name)}"
        f" ({timezone_name})"
    )
    st.metric("Confirmed absences", response.total)
    st.dataframe(
        display_call_off_rows(response.items, timezone_name),
        hide_index=True,
        width="stretch",
    )
