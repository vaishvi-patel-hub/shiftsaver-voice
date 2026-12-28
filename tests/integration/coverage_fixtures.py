import json
import sqlite3


def insert_employee(connection: sqlite3.Connection, staff_id: str) -> None:
    connection.execute(
        """
        INSERT INTO employees (
            staff_id, carecenter_id, display_name, employee_code,
            staff_mobile_number, roles, qualifications, certifications,
            active, contact_allowed, weekly_hours_limit, overtime_limit
        ) VALUES (?, ?, ?, ?, NULL, ?, ?, ?, 1, 0, NULL, NULL)
        """,
        (
            staff_id,
            "demo-carecenter-001",
            "Synthetic Employee Name",
            f"CODE-{staff_id}",
            json.dumps(["caregiver"]),
            "[]",
            "[]",
        ),
    )


def insert_shift(
    connection: sqlite3.Connection, shift_id: str, staff_id: str
) -> None:
    connection.execute(
        """
        INSERT INTO shifts (
            shift_id, carecenter_id, staff_id, work_date, role,
            required_qualifications, starts_at, ends_at, status
        ) VALUES (?, ?, ?, '2026-12-28', 'caregiver', '[]',
                  '2026-12-28T08:00:00Z', '2026-12-28T16:00:00Z', 'scheduled')
        """,
        (shift_id, "demo-carecenter-001", staff_id),
    )


def insert_case(
    connection: sqlite3.Connection,
    case_id: str,
    *,
    state: str = "verifying",
    opened_at: str = "2026-12-27T10:00:00Z",
    staff_id: str | None = None,
    shift_id: str | None = None,
    escalation_reason: str | None = None,
) -> None:
    connection.execute(
        """
        INSERT INTO coverage_cases (
            case_id, source, source_event_key, provider_call_id, staff_id,
            shift_id, state, opened_at, updated_at, escalation_reason
        ) VALUES (?, 'phase1_simulation', ?, NULL, ?, ?, ?, ?, ?, ?)
        """,
        (
            case_id,
            f"sensitive-source-event-{case_id}",
            staff_id,
            shift_id,
            state,
            opened_at,
            opened_at,
            escalation_reason,
        ),
    )


def insert_call_off(
    connection: sqlite3.Connection,
    *,
    call_off_id: str,
    case_id: str,
    staff_id: str,
    shift_id: str,
    confirmed_at: str = "2026-12-27T10:05:00Z",
) -> None:
    connection.execute(
        """
        INSERT INTO call_offs (
            call_off_id, case_id, staff_id, shift_id, reason_category,
            confirmed_at, idempotency_key
        ) VALUES (?, ?, ?, ?, 'illness', ?, ?)
        """,
        (
            call_off_id,
            case_id,
            staff_id,
            shift_id,
            confirmed_at,
            f"sensitive-idempotency-{call_off_id}",
        ),
    )
