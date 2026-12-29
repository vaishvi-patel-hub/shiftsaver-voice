"""Pydantic models: the shape of every piece of data that moves through the system."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import AliasChoices, BaseModel, Field


class Staff(BaseModel):
    id: str
    employee_id: str
    first_name: str
    last_name: str
    phone: str
    date_of_birth: str
    role: str
    certifications: list[str] = []
    units: list[str] = []
    max_acuity: int = Field(ge=1, le=3, validation_alias=AliasChoices("max_acuity", "acuity_level"))
    desired_weekly_hours: float
    max_weekly_hours: float
    hourly_rate: float
    pin_hash: str = ""                 # PBKDF2 hash of the 4-digit PIN; never the PIN itself
    status: Literal["active", "inactive"] = "active"
    unavailable_days: list[int] = []   # day offsets the person cannot work (PTO etc.)
    pickup_days: list[int] = []        # day offsets on which they picked up an extra shift
    notes: str = ""

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


class Shift(BaseModel):
    id: str
    start: datetime
    end: datetime
    unit: str
    role: str
    required_certifications: list[str] = []
    acuity: int = 1
    assigned_staff_id: Optional[str] = None
    status: Literal["scheduled", "open", "filled"] = "scheduled"
    parent_id: Optional[str] = None    # set on the held half of a split (partial) shift

    @property
    def hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600


class Candidate(BaseModel):
    staff_id: str
    name: str
    score: float
    components: dict[str, float]
    reason: str


class Excluded(BaseModel):
    staff_id: str
    name: str
    reason: str


# ---- What Retell sends us --------------------------------------------------

class RetellFunctionRequest(BaseModel):
    """Body of a custom-function request (with 'Payload: args only' turned OFF)."""
    name: str
    call: dict[str, Any] = {}
    args: dict[str, Any] = {}


class RetellWebhook(BaseModel):
    event: str
    call: dict[str, Any]


# ---- Arguments the LLM fills in for each function -----------------------------

class VerifyCallerArgs(BaseModel):
    employee_id: str = Field(min_length=1, max_length=20)
    date_of_birth: str = Field(default="", description="Date of birth; must match the employee record for verification")
    pin: str = Field(default="", max_length=10, description="4-digit PIN")


class VerifyCodeArgs(BaseModel):
    code: str = Field(min_length=1, max_length=12)


class GetShiftArgs(BaseModel):
    shift_date: str = Field(description="YYYY-MM-DD, the date the caller says")
    start_time: str = Field(description="HH:MM 24-hour, the start time the caller says")


class LogCallOffArgs(BaseModel):
    reason: str = Field(default="not given", max_length=200)


class DeclineArgs(BaseModel):
    reason: str = Field(default="not given", max_length=200)
    available_from: str = Field(default="", max_length=5, description="HH:MM, only for a partial shift")


class CancelBookingArgs(BaseModel):
    shift_date: str = Field(description="YYYY-MM-DD of the picked-up shift to give back")
    start_time: str = Field(description="HH:MM 24-hour start time of that shift")


class SwapShiftsArgs(BaseModel):
    my_shift_date: str = Field(description="YYYY-MM-DD of the caller's own shift")
    my_start_time: str = Field(description="HH:MM 24-hour start of the caller's own shift")
    other_employee_id: str = Field(min_length=1, max_length=20, description="Employee ID of the colleague")
    other_shift_date: str = Field(description="YYYY-MM-DD of the colleague's shift")
    other_start_time: str = Field(description="HH:MM 24-hour start of the colleague's shift")
