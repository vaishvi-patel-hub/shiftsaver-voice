from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CoverageCaseState = Literal[
    "verifying",
    "needs_review",
    "searching",
    "offering",
    "filled",
    "escalated",
]
CoverageSource = Literal["phase1_simulation", "phase2_retell"]


class CoverageCaseSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    source: CoverageSource
    staff_id: str | None = None
    shift_id: str | None = None
    state: CoverageCaseState
    opened_at: datetime
    updated_at: datetime
    has_confirmed_call_off: bool
    escalation_required: bool

    @field_validator("opened_at", "updated_at")
    @classmethod
    def require_utc_instant(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("A timezone-aware timestamp is required.")
        return value.astimezone(timezone.utc)


class CallOffSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_off_id: str = Field(min_length=1)
    case_id: str = Field(min_length=1)
    staff_id: str = Field(min_length=1)
    shift_id: str = Field(min_length=1)
    reason_category: str | None = None
    confirmed_at: datetime

    @field_validator("confirmed_at")
    @classmethod
    def require_utc_instant(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("A timezone-aware timestamp is required.")
        return value.astimezone(timezone.utc)


class CoverageCaseListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CoverageCaseSummary]
    total: int = Field(ge=0)


class CallOffListResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CallOffSummary]
    total: int = Field(ge=0)


class CoverageCaseDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    coverage_case: CoverageCaseSummary
    call_off: CallOffSummary | None
