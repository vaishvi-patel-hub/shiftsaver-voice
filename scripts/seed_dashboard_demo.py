import argparse
import json
import sqlite3
from datetime import datetime, timedelta, timezone

from shiftsaver_voice_api.config import ConfigurationError, Settings
from shiftsaver_voice_api.database.connection import Database

DEMO_PREFIX = "demo-dashboard-"


def _utc_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def seed_dashboard_demo(settings: Settings) -> tuple[int, int]:
    database = Database(settings.database_path)
    database.initialize(
        carecenter_id=settings.carecenter_id,
        display_name=settings.carecenter_display_name,
        timezone=settings.carecenter_timezone,
    )

    now = datetime.now(timezone.utc).replace(microsecond=0)
    employees = [
        (f"{DEMO_PREFIX}staff-{number:03}", f"{DEMO_PREFIX}employee-{number:03}")
        for number in range(1, 5)
    ]
    cases = (
        ("verifying", None, None, None),
        ("needs_review", None, None, "Synthetic review escalation"),
        ("searching", employees[0][0], f"{DEMO_PREFIX}shift-001", None),
        ("offering", employees[1][0], f"{DEMO_PREFIX}shift-002", None),
        ("filled", employees[2][0], f"{DEMO_PREFIX}shift-003", None),
        ("escalated", employees[3][0], f"{DEMO_PREFIX}shift-004", "Synthetic coverage escalation"),
    )
    call_off_case_indexes = {2, 4}

    with database.transaction(immediate=True) as connection:
        existing_demo_data = connection.execute(
            """
            SELECT 1
            FROM employees
            WHERE staff_id LIKE ?
            UNION ALL
            SELECT 1
            FROM coverage_cases
            WHERE case_id LIKE ?
            LIMIT 1
            """,
            (f"{DEMO_PREFIX}%", f"{DEMO_PREFIX}%"),
        ).fetchone()
        if existing_demo_data is not None:
            raise ValueError(
                "Dashboard demo records already exist in this database. "
                "Use a fresh local database to seed them again."
            )

        for staff_id, employee_code in employees:
            connection.execute(
                """
                INSERT INTO employees (
                    staff_id, carecenter_id, display_name, employee_code,
                    staff_mobile_number, roles, qualifications, certifications,
                    active, contact_allowed, weekly_hours_limit, overtime_limit
                ) VALUES (?, ?, ?, ?, NULL, ?, '[]', '[]', 1, 0, NULL, NULL)
                """,
                (
                    staff_id,
                    settings.carecenter_id,
                    f"Synthetic Demo Employee {staff_id[-3:]}",
                    employee_code,
                    json.dumps(["caregiver"]),
                ),
            )

        shift_start = now + timedelta(days=1, hours=8)
        for index, (staff_id, _) in enumerate(employees, start=1):
            starts_at = shift_start + timedelta(days=index - 1)
            ends_at = starts_at + timedelta(hours=8)
            connection.execute(
                """
                INSERT INTO shifts (
                    shift_id, carecenter_id, staff_id, work_date, role,
                    required_qualifications, starts_at, ends_at, status
                ) VALUES (?, ?, ?, ?, 'caregiver', '[]', ?, ?, ?)
                """,
                (
                    f"{DEMO_PREFIX}shift-{index:03}",
                    settings.carecenter_id,
                    staff_id,
                    starts_at.date().isoformat(),
                    _utc_timestamp(starts_at),
                    _utc_timestamp(ends_at),
                    "filled" if index == 3 else "scheduled",
                ),
            )

        for index, (state, staff_id, shift_id, escalation_reason) in enumerate(
            cases
        ):
            opened_at = now - timedelta(hours=3 * index)
            case_id = f"{DEMO_PREFIX}case-{state}"
            connection.execute(
                """
                INSERT INTO coverage_cases (
                    case_id, source, source_event_key, provider_call_id,
                    staff_id, shift_id, state, opened_at, updated_at,
                    escalation_reason
                ) VALUES (?, 'phase1_simulation', ?, NULL, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    f"{DEMO_PREFIX}event-{state}",
                    staff_id,
                    shift_id,
                    state,
                    _utc_timestamp(opened_at),
                    _utc_timestamp(opened_at + timedelta(minutes=5)),
                    escalation_reason,
                ),
            )

            if index in call_off_case_indexes:
                connection.execute(
                    """
                    INSERT INTO call_offs (
                        call_off_id, case_id, staff_id, shift_id,
                        reason_category, confirmed_at, idempotency_key
                    ) VALUES (?, ?, ?, ?, 'illness', ?, ?)
                    """,
                    (
                        f"{DEMO_PREFIX}calloff-{state}",
                        case_id,
                        staff_id,
                        shift_id,
                        _utc_timestamp(opened_at + timedelta(minutes=2)),
                        f"{DEMO_PREFIX}idempotency-{state}",
                    ),
                )

    return len(cases), len(call_off_case_indexes)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Insert synthetic dashboard records into the configured SQLite database."
    )
    parser.add_argument(
        "--confirm-demo-data",
        action="store_true",
        help="confirm this is a local development database for synthetic records",
    )
    args = parser.parse_args()
    if not args.confirm_demo_data:
        parser.error(
            "Pass --confirm-demo-data only for a local development database."
        )

    try:
        settings = Settings.from_env()
        case_count, call_off_count = seed_dashboard_demo(settings)
    except (ConfigurationError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))

    print(
        f"Seeded {case_count} synthetic coverage cases and "
        f"{call_off_count} confirmed call-offs."
    )


if __name__ == "__main__":
    main()
