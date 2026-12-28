from datetime import datetime, timezone

from shiftsaver_voice_api.dashboard.api_client import (
    DashboardAPIClient,
    DashboardAPIError,
)
from shiftsaver_voice_api.dashboard.views import format_timestamp
from shiftsaver_voice_api.schemas.coverage import CoverageCaseDetail


def format_case_detail(
    detail: CoverageCaseDetail, timezone_name: str
) -> dict[str, str]:
    case = detail.coverage_case
    result = {
        "Case ID": case.case_id,
        "Source": case.source,
        "State": case.state,
        "Staff ID": case.staff_id or "Unavailable",
        "Shift ID": case.shift_id or "Unavailable",
        "Confirmed absence": "Yes" if case.has_confirmed_call_off else "No",
        "Escalation required": "Yes" if case.escalation_required else "No",
        "Opened": format_timestamp(case.opened_at, timezone_name),
        "Updated": format_timestamp(case.updated_at, timezone_name),
    }
    if detail.call_off is not None:
        result.update(
            {
                "CallOff ID": detail.call_off.call_off_id,
                "CallOff staff ID": detail.call_off.staff_id,
                "CallOff shift ID": detail.call_off.shift_id,
                "Reason category": (
                    detail.call_off.reason_category or "Not specified"
                ),
                "Confirmed at": format_timestamp(
                    detail.call_off.confirmed_at,
                    timezone_name,
                ),
            }
        )
    return result


def render_case_detail(
    st,
    api_client: DashboardAPIClient,
    case_id: str,
    timezone_name: str,
) -> None:
    try:
        detail = api_client.get_coverage_case(case_id)
    except DashboardAPIError as error:
        st.error(str(error))
        return

    st.subheader(f"Case details: {case_id}")
    st.caption(
        f"Details loaded {format_timestamp(datetime.now(timezone.utc), timezone_name)}"
        f" ({timezone_name})"
    )
    st.json(format_case_detail(detail, timezone_name))
