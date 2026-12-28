from datetime import datetime, timezone
from unittest.mock import MagicMock

from shiftsaver_voice_api.dashboard.api_client import DashboardAPIError
from shiftsaver_voice_api.dashboard.views.call_offs import display_call_off_rows
from shiftsaver_voice_api.dashboard.views.call_offs import render_call_offs_view
from shiftsaver_voice_api.schemas.coverage import CallOffSummary


def test_call_off_rows_show_confirmed_records_and_only_employee_ids():
    call_off = CallOffSummary(
        call_off_id="calloff-001",
        case_id="case-001",
        staff_id="staff-001",
        shift_id="shift-001",
        reason_category="illness",
        confirmed_at=datetime(2026, 12, 27, 12, tzinfo=timezone.utc),
    )

    row = display_call_off_rows([call_off], "UTC")[0]

    assert row["CallOff ID"] == "calloff-001"
    assert row["Staff ID"] == "staff-001"
    assert row["Shift ID"] == "shift-001"
    assert row["Reason category"] == "illness"
    assert not any("Name" in key or "Code" in key for key in row)


def test_call_off_view_reports_backend_error_without_stale_data():
    st = MagicMock()
    st.date_input.return_value = ()
    client = MagicMock()
    client.list_call_offs.side_effect = DashboardAPIError(
        "Dashboard data is currently unavailable."
    )

    render_call_offs_view(st, client, "UTC")

    st.error.assert_called_once_with("Dashboard data is currently unavailable.")
    st.dataframe.assert_not_called()
