from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from shiftsaver_voice_api.schemas.coverage import (
    CallOffSummary,
    CoverageCaseDetail,
    CoverageCaseSummary,
)


def test_case_projection_accepts_nullable_employee_and_shift_references():
    case = CoverageCaseSummary(
        case_id="case-001",
        source="phase1_simulation",
        staff_id=None,
        shift_id=None,
        state="verifying",
        opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
        has_confirmed_call_off=False,
        escalation_required=False,
    )

    assert case.staff_id is None
    assert case.shift_id is None


@pytest.mark.parametrize(
    "sensitive_field",
    [
        "source_event_key",
        "provider_call_id",
        "idempotency_key",
        "escalation_reason",
        "staff_mobile_number",
        "display_name",
        "employee_code",
        "transcript",
    ],
)
def test_case_projection_rejects_sensitive_or_unknown_fields(sensitive_field):
    payload = {
        "case_id": "case-001",
        "source": "phase1_simulation",
        "staff_id": "staff-001",
        "shift_id": "shift-001",
        "state": "searching",
        "opened_at": datetime(2026, 12, 27, tzinfo=timezone.utc),
        "updated_at": datetime(2026, 12, 27, tzinfo=timezone.utc),
        "has_confirmed_call_off": False,
        "escalation_required": False,
        sensitive_field: "must-not-be-projected",
    }

    with pytest.raises(ValidationError):
        CoverageCaseSummary.model_validate(payload)


def test_call_off_projection_rejects_idempotency_key_and_employee_details():
    payload = {
        "call_off_id": "calloff-001",
        "case_id": "case-001",
        "staff_id": "staff-001",
        "shift_id": "shift-001",
        "reason_category": "illness",
        "confirmed_at": datetime(2026, 12, 27, tzinfo=timezone.utc),
        "idempotency_key": "secret-idempotency-key",
    }

    with pytest.raises(ValidationError):
        CallOffSummary.model_validate(payload)


def test_case_detail_allows_only_a_persisted_call_off_or_null():
    detail = CoverageCaseDetail(
        coverage_case=CoverageCaseSummary(
            case_id="case-001",
            source="phase1_simulation",
            staff_id=None,
            shift_id=None,
            state="needs_review",
            opened_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            updated_at=datetime(2026, 12, 27, tzinfo=timezone.utc),
            has_confirmed_call_off=False,
            escalation_required=True,
        ),
        call_off=None,
    )

    assert detail.call_off is None
