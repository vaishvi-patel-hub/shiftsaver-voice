from datetime import datetime, timezone
from unittest.mock import MagicMock

from shiftsaver_voice_api.dashboard.api_client import DashboardAPIError
from shiftsaver_voice_api.dashboard.views.case_detail import format_case_detail
from shiftsaver_voice_api.dashboard.views.case_detail import render_case_detail
from shiftsaver_voice_api.schemas.coverage import (
    CallOffSummary,
    CoverageCaseDetail,
    CoverageCaseSummary,
)


def test_case_detail_renders_escalation_indicator_without_raw_reason():
    detail = CoverageCaseDetail(
        coverage_case=CoverageCaseSummary(
            case_id="case-001",
            source="phase1_simulation",
            staff_id=None,
            shift_id=None,
            state="escalated",
            opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            has_confirmed_call_off=False,
            escalation_required=True,
        ),
        call_off=None,
    )

    rendered = format_case_detail(detail, "UTC")

    assert rendered["Escalation required"] == "Yes"
    assert rendered["Staff ID"] == "Unavailable"
    assert rendered["Confirmed absence"] == "No"
    assert "escalation_reason" not in rendered


def test_case_detail_shows_only_linked_call_off():
    detail = CoverageCaseDetail(
        coverage_case=CoverageCaseSummary(
            case_id="case-001",
            source="phase1_simulation",
            staff_id="staff-001",
            shift_id="shift-001",
            state="searching",
            opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            has_confirmed_call_off=True,
            escalation_required=False,
        ),
        call_off=CallOffSummary(
            call_off_id="calloff-001",
            case_id="case-001",
            staff_id="staff-001",
            shift_id="shift-001",
            reason_category=None,
            confirmed_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        ),
    )

    rendered = format_case_detail(detail, "UTC")

    assert rendered["CallOff ID"] == "calloff-001"
    assert rendered["CallOff staff ID"] == "staff-001"


def test_case_detail_reports_error_without_rendering_cached_content():
    st = MagicMock()
    client = MagicMock()
    client.get_coverage_case.side_effect = DashboardAPIError(
        "The requested coverage record was not found."
    )

    render_case_detail(st, client, "case-001", "UTC")

    st.error.assert_called_once_with("The requested coverage record was not found.")
    st.json.assert_not_called()
