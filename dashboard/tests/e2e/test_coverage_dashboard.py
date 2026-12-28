from datetime import datetime, timezone
from pathlib import Path

from streamlit.testing.v1 import AppTest

from shiftsaver_voice_api.dashboard.api_client import DashboardAPIClient
from shiftsaver_voice_api.schemas.coverage import (
    CallOffListResponse,
    CallOffSummary,
    CoverageCaseDetail,
    CoverageCaseListResponse,
    CoverageCaseSummary,
)


class SyntheticDashboardClient:
    def __init__(self):
        self.case = CoverageCaseSummary(
            case_id="case-e2e",
            source="phase1_simulation",
            staff_id="staff-e2e",
            shift_id="shift-e2e",
            state="searching",
            opened_at=datetime(2026, 12, 27, 10, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, 11, tzinfo=timezone.utc),
            has_confirmed_call_off=True,
            escalation_required=False,
        )
        self.call_off = CallOffSummary(
            call_off_id="calloff-e2e",
            case_id="case-e2e",
            staff_id="staff-e2e",
            shift_id="shift-e2e",
            reason_category="illness",
            confirmed_at=datetime(2026, 12, 27, 10, tzinfo=timezone.utc),
        )

    def list_coverage_cases(self, **_kwargs):
        return CoverageCaseListResponse(items=[self.case], total=1)

    def list_call_offs(self, **_kwargs):
        return CallOffListResponse(items=[self.call_off], total=1)

    def get_coverage_case(self, _case_id):
        return CoverageCaseDetail(
            coverage_case=self.case,
            call_off=self.call_off,
        )

    def close(self):
        pass


def test_streamlit_dashboard_renders_cases_and_call_offs_without_login(
    monkeypatch,
):
    synthetic_client = SyntheticDashboardClient()
    monkeypatch.setenv("CARETAKER_CARECENTER_TIMEZONE", "UTC")
    monkeypatch.setattr(
        DashboardAPIClient,
        "from_env",
        classmethod(lambda _cls: synthetic_client),
    )
    app_path = (
        Path(__file__).resolve().parents[2]
        / "src/shiftsaver_voice_api/dashboard/app.py"
    )

    app = AppTest.from_file(str(app_path), default_timeout=15).run()

    assert not app.exception
    assert app.title[0].value == "ShiftSaver Voice Operations"
    assert len(app.get("text_input")) == 0
    assert len(app.get("password")) == 0
    assert app.metric[0].value == "1"
    assert app.metric[1].value == "1"
