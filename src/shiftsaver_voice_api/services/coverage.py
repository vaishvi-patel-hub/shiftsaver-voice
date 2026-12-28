import sqlite3
from datetime import datetime

from pydantic import ValidationError

from shiftsaver_voice_api.audit import append_audit_event
from shiftsaver_voice_api.database.connection import Database
from shiftsaver_voice_api.errors import APIError
from shiftsaver_voice_api.repositories.coverage import (
    find_coverage_case,
    list_call_offs as read_call_offs,
    list_coverage_cases as read_coverage_cases,
)
from shiftsaver_voice_api.schemas.coverage import (
    CallOffListResponse,
    CallOffSummary,
    CoverageCaseDetail,
    CoverageCaseListResponse,
    CoverageCaseSummary,
)
from shiftsaver_voice_api.security.dependencies import ActorRole


def _validate_time_range(
    start: datetime | None, end: datetime | None
) -> None:
    for value in (start, end):
        if value is not None and (
            value.tzinfo is None or value.utcoffset() is None
        ):
            raise APIError(
                422,
                "validation_error",
                "Time filters must include a timezone.",
            )
    if start is not None and end is not None and start > end:
        raise APIError(
            422,
            "validation_error",
            "The start of the time range must not be after its end.",
        )


def _case_summary(row: sqlite3.Row) -> CoverageCaseSummary:
    state = row["state"]
    return CoverageCaseSummary(
        case_id=row["case_id"],
        source=row["source"],
        staff_id=row["staff_id"],
        shift_id=row["shift_id"],
        state=state,
        opened_at=row["opened_at"],
        updated_at=row["updated_at"],
        has_confirmed_call_off=bool(row["has_confirmed_call_off"]),
        escalation_required=state in {"needs_review", "escalated"},
    )


def _call_off_summary(row: sqlite3.Row) -> CallOffSummary:
    return CallOffSummary(
        call_off_id=row["call_off_id"],
        case_id=row["case_id"],
        staff_id=row["staff_id"],
        shift_id=row["shift_id"],
        reason_category=row["reason_category"],
        confirmed_at=row["confirmed_at"],
    )


def _validate_call_off_links(
    row: sqlite3.Row,
    *,
    case_staff_id: str | None,
    case_shift_id: str | None,
) -> None:
    if (
        row["staff_id"] != case_staff_id
        or row["shift_id"] != case_shift_id
        or row["staff_id"] != row["shift_staff_id"]
    ):
        raise APIError(
            500,
            "stored_data_invalid",
            "Stored coverage data is invalid.",
        )


def list_coverage_cases(
    database: Database,
    *,
    states: list[str] | None,
    opened_from: datetime | None,
    opened_to: datetime | None,
    actor_role: ActorRole,
) -> CoverageCaseListResponse:
    _validate_time_range(opened_from, opened_to)
    try:
        with database.transaction(immediate=True) as connection:
            rows = read_coverage_cases(
                connection,
                states=states,
                opened_from=opened_from,
                opened_to=opened_to,
            )
            for row in rows:
                # The schema permits a call-off only after the shift is confirmed.
                if row["has_confirmed_call_off"]:
                    case_row, call_off = find_coverage_case(
                        connection, row["case_id"]
                    )
                    if case_row is None or call_off is None:
                        raise APIError(
                            500,
                            "stored_data_invalid",
                            "Stored coverage data is invalid.",
                        )
                    _validate_call_off_links(
                        call_off,
                        case_staff_id=case_row["staff_id"],
                        case_shift_id=case_row["shift_id"],
                    )
            result = CoverageCaseListResponse(
                items=[_case_summary(row) for row in rows],
                total=len(rows),
            )
            append_audit_event(
                connection,
                actor_role=actor_role,
                action="read",
                staff_id=None,
                outcome="success",
            )
    except APIError:
        raise
    except (sqlite3.Error, ValidationError, ValueError) as error:
        if isinstance(error, sqlite3.Error):
            raise APIError(
                503,
                "database_unavailable",
                "The database operation could not be completed.",
            ) from error
        raise APIError(
            500,
            "stored_data_invalid",
            "Stored coverage data is invalid.",
        ) from error
    return result


def list_call_offs(
    database: Database,
    *,
    confirmed_from: datetime | None,
    confirmed_to: datetime | None,
    actor_role: ActorRole,
) -> CallOffListResponse:
    _validate_time_range(confirmed_from, confirmed_to)
    try:
        with database.transaction(immediate=True) as connection:
            rows = read_call_offs(
                connection,
                confirmed_from=confirmed_from,
                confirmed_to=confirmed_to,
            )
            for row in rows:
                _validate_call_off_links(
                    row,
                    case_staff_id=row["case_staff_id"],
                    case_shift_id=row["case_shift_id"],
                )
            result = CallOffListResponse(
                items=[_call_off_summary(row) for row in rows],
                total=len(rows),
            )
            append_audit_event(
                connection,
                actor_role=actor_role,
                action="read",
                staff_id=None,
                outcome="success",
            )
    except APIError:
        raise
    except (sqlite3.Error, ValidationError, ValueError) as error:
        if isinstance(error, sqlite3.Error):
            raise APIError(
                503,
                "database_unavailable",
                "The database operation could not be completed.",
            ) from error
        raise APIError(
            500,
            "stored_data_invalid",
            "Stored coverage data is invalid.",
        ) from error
    return result


def get_coverage_case(
    database: Database,
    case_id: str,
    *,
    actor_role: ActorRole,
) -> CoverageCaseDetail:
    try:
        with database.transaction(immediate=True) as connection:
            case_row, call_off_row = find_coverage_case(connection, case_id)
            if case_row is None:
                raise APIError(404, "not_found", "Coverage case not found.")
            if call_off_row is not None:
                _validate_call_off_links(
                    call_off_row,
                    case_staff_id=case_row["staff_id"],
                    case_shift_id=case_row["shift_id"],
                )
            case = CoverageCaseSummary(
                case_id=case_row["case_id"],
                source=case_row["source"],
                staff_id=case_row["staff_id"],
                shift_id=case_row["shift_id"],
                state=case_row["state"],
                opened_at=case_row["opened_at"],
                updated_at=case_row["updated_at"],
                has_confirmed_call_off=call_off_row is not None,
                escalation_required=case_row["state"]
                in {"needs_review", "escalated"},
            )
            call_off = (
                _call_off_summary(call_off_row)
                if call_off_row is not None
                else None
            )
            result = CoverageCaseDetail(
                coverage_case=case,
                call_off=call_off,
            )
            append_audit_event(
                connection,
                actor_role=actor_role,
                action="read",
                staff_id=case_row["staff_id"],
                outcome="success",
            )
    except APIError:
        raise
    except (sqlite3.Error, ValidationError, ValueError) as error:
        if isinstance(error, sqlite3.Error):
            raise APIError(
                503,
                "database_unavailable",
                "The database operation could not be completed.",
            ) from error
        raise APIError(
            500,
            "stored_data_invalid",
            "Stored coverage data is invalid.",
        ) from error
    return result
