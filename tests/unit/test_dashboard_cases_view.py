from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from shiftsaver_voice_api.dashboard.api_client import DashboardAPIError
from shiftsaver_voice_api.dashboard.views.cases import (
    CASE_STATES,
    display_case_rows,
    opened_at_filters,
    render_cases_view,
)
from shiftsaver_voice_api.schemas.coverage import CoverageCaseSummary


@pytest.mark.parametrize("state", CASE_STATES)
def test_case_rows_preserve_each_supported_state(state):
    case = CoverageCaseSummary(
        case_id="case-001",
        source="phase1_simulation",
        staff_id=None,
        shift_id=None,
        state=state,
        opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        has_confirmed_call_off=False,
        escalation_required=state in {"needs_review", "escalated"},
    )

    assert display_case_rows([case], "UTC")[0]["State"] == state


def test_case_rows_distinguish_confirmed_and_unconfirmed_absence():
    cases = [
        CoverageCaseSummary(
            case_id="case-confirmed",
            source="phase1_simulation",
            staff_id="staff-001",
            shift_id="shift-001",
            state="searching",
            opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            has_confirmed_call_off=True,
            escalation_required=False,
        ),
        CoverageCaseSummary(
            case_id="case-incomplete",
            source="phase2_retell",
            staff_id=None,
            shift_id=None,
            state="needs_review",
            opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            has_confirmed_call_off=False,
            escalation_required=True,
        ),
    ]

    rows = display_case_rows(cases, "UTC")

    assert rows[0]["Confirmed absence"] == "Yes"
    assert rows[1]["Confirmed absence"] == "No"
    assert rows[1]["Staff ID"] == "Unavailable"
    assert rows[1]["Escalation required"] == "Yes"
    assert all("Name" not in key for row in rows for key in row)


def test_case_rows_render_datetimes_in_configured_timezone():
    case = CoverageCaseSummary(
        case_id="case-001",
        source="phase1_simulation",
        staff_id="staff-001",
        shift_id="shift-001",
        state="searching",
        opened_at=datetime(2026, 12, 27, 12, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 27, 12, tzinfo=timezone.utc),
        has_confirmed_call_off=False,
        escalation_required=False,
    )

    row = display_case_rows([case], "America/New_York")[0]

    assert row["Opened (America/New_York)"].startswith("2026-12-27 07:00")


def test_opened_at_filter_uses_carecenter_local_day_boundaries():
    start, end = opened_at_filters(
        (datetime(2026, 12, 27).date(), datetime(2026, 12, 27).date()),
        "America/New_York",
    )

    assert start.isoformat() == "2026-12-27T05:00:00+00:00"
    assert end.date().isoformat() == "2026-12-28"


def test_case_view_shows_api_error_without_falling_back_to_old_rows():
    st = MagicMock()
    st.multiselect.return_value = []
    st.date_input.return_value = ()
    client = MagicMock()
    client.list_coverage_cases.side_effect = DashboardAPIError(
        "Dashboard data is currently unavailable."
    )

    render_cases_view(st, client, "UTC")

    st.error.assert_called_once_with("Dashboard data is currently unavailable.")
    st.dataframe.assert_not_called()
