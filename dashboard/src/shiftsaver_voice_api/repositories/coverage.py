import sqlite3
from datetime import datetime, timezone
from typing import Sequence


def _utc_parameter(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def list_coverage_cases(
    connection: sqlite3.Connection,
    *,
    states: Sequence[str] | None,
    opened_from: datetime | None,
    opened_to: datetime | None,
) -> list[sqlite3.Row]:
    clauses: list[str] = []
    parameters: list[str] = []

    if states:
        placeholders = ", ".join("?" for _ in states)
        clauses.append(f"coverage_cases.state IN ({placeholders})")
        parameters.extend(states)
    if opened_from is not None:
        clauses.append("julianday(coverage_cases.opened_at) >= julianday(?)")
        parameters.append(_utc_parameter(opened_from))
    if opened_to is not None:
        clauses.append("julianday(coverage_cases.opened_at) <= julianday(?)")
        parameters.append(_utc_parameter(opened_to))

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return connection.execute(
        f"""
        SELECT
            coverage_cases.case_id,
            coverage_cases.source,
            coverage_cases.staff_id,
            coverage_cases.shift_id,
            coverage_cases.state,
            coverage_cases.opened_at,
            coverage_cases.updated_at,
            CASE WHEN call_offs.call_off_id IS NULL THEN 0 ELSE 1 END
                AS has_confirmed_call_off
        FROM coverage_cases
        LEFT JOIN call_offs ON call_offs.case_id = coverage_cases.case_id
        {where_clause}
        ORDER BY julianday(coverage_cases.opened_at) DESC,
                 coverage_cases.case_id ASC
        """,
        parameters,
    ).fetchall()


def list_call_offs(
    connection: sqlite3.Connection,
    *,
    confirmed_from: datetime | None,
    confirmed_to: datetime | None,
) -> list[sqlite3.Row]:
    clauses: list[str] = []
    parameters: list[str] = []
    if confirmed_from is not None:
        clauses.append("julianday(call_offs.confirmed_at) >= julianday(?)")
        parameters.append(_utc_parameter(confirmed_from))
    if confirmed_to is not None:
        clauses.append("julianday(call_offs.confirmed_at) <= julianday(?)")
        parameters.append(_utc_parameter(confirmed_to))

    where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return connection.execute(
        f"""
        SELECT
            call_offs.call_off_id,
            call_offs.case_id,
            call_offs.staff_id,
            call_offs.shift_id,
            call_offs.reason_category,
            call_offs.confirmed_at,
            coverage_cases.staff_id AS case_staff_id,
            coverage_cases.shift_id AS case_shift_id,
            shifts.staff_id AS shift_staff_id
        FROM call_offs
        LEFT JOIN coverage_cases ON coverage_cases.case_id = call_offs.case_id
        LEFT JOIN shifts ON shifts.shift_id = call_offs.shift_id
        {where_clause}
        ORDER BY julianday(call_offs.confirmed_at) DESC,
                 call_offs.call_off_id ASC
        """,
        parameters,
    ).fetchall()


def find_coverage_case(
    connection: sqlite3.Connection, case_id: str
) -> tuple[sqlite3.Row | None, sqlite3.Row | None]:
    case = connection.execute(
        """
        SELECT
            case_id,
            source,
            staff_id,
            shift_id,
            state,
            opened_at,
            updated_at
        FROM coverage_cases
        WHERE case_id = ?
        """,
        (case_id,),
    ).fetchone()
    if case is None:
        return None, None

    call_off = connection.execute(
        """
        SELECT
            call_offs.call_off_id,
            call_offs.case_id,
            call_offs.staff_id,
            call_offs.shift_id,
            call_offs.reason_category,
            call_offs.confirmed_at,
            shifts.staff_id AS shift_staff_id
        FROM call_offs
        LEFT JOIN shifts ON shifts.shift_id = call_offs.shift_id
        WHERE call_offs.case_id = ?
        """,
        (case_id,),
    ).fetchone()
    return case, call_off
