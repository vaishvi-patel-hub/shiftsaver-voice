import sqlite3

from tests.integration.coverage_fixtures import (
    insert_call_off,
    insert_case,
    insert_employee,
    insert_shift,
)


SERVICE_HEADERS = {"X-API-Key": "test-service-key"}


def test_case_list_includes_unconfirmed_cases_and_filters_by_opened_at(
    client, database
):
    with database.transaction() as connection:
        insert_case(
            connection,
            "case-old",
            opened_at="2026-11-30T23:59:59Z",
        )
        insert_case(
            connection,
            "case-in-range",
            state="needs_review",
            opened_at="2026-12-01T00:00:00Z",
            escalation_reason="private reason must not be returned",
        )
        insert_case(
            connection,
            "case-searching",
            state="searching",
            opened_at="2026-12-15T12:00:00Z",
        )

    all_cases = client.get("/coverage-cases", headers=SERVICE_HEADERS)
    filtered = client.get(
        "/coverage-cases?state=searching"
        "&opened_from=2026-12-01T00:00:00Z"
        "&opened_to=2026-12-31T23:59:59Z",
        headers=SERVICE_HEADERS,
    )

    assert all_cases.status_code == 200
    assert all_cases.json()["total"] == 3
    assert {item["case_id"] for item in all_cases.json()["items"]} == {
        "case-old",
        "case-in-range",
        "case-searching",
    }
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["case_id"] == "case-searching"
    assert filtered.json()["items"][0]["has_confirmed_call_off"] is False
    assert "private reason" not in filtered.text


def test_case_list_includes_every_supported_state(client, database):
    states = (
        "verifying",
        "needs_review",
        "searching",
        "offering",
        "filled",
        "escalated",
    )
    with database.transaction() as connection:
        for state in states:
            insert_case(
                connection,
                f"case-{state}",
                state=state,
                escalation_reason=(
                    "synthetic" if state in {"needs_review", "escalated"} else None
                ),
            )

    response = client.get("/coverage-cases", headers=SERVICE_HEADERS)

    assert response.status_code == 200
    assert response.json()["total"] == len(states)
    assert {item["state"] for item in response.json()["items"]} == set(states)


def test_case_and_call_off_projections_exclude_private_fields(client, database):
    with database.transaction() as connection:
        insert_employee(connection, "staff-001")
        insert_shift(connection, "shift-001", "staff-001")
        insert_case(
            connection,
            "case-001",
            state="searching",
            staff_id="staff-001",
            shift_id="shift-001",
        )
        insert_call_off(
            connection,
            call_off_id="calloff-001",
            case_id="case-001",
            staff_id="staff-001",
            shift_id="shift-001",
        )

    case_list = client.get("/coverage-cases", headers=SERVICE_HEADERS)
    call_off_list = client.get("/call-offs", headers=SERVICE_HEADERS)
    detail = client.get("/coverage-cases/case-001", headers=SERVICE_HEADERS)

    assert case_list.status_code == call_off_list.status_code == detail.status_code == 200
    case_payload = case_list.json()
    call_off_payload = call_off_list.json()
    detail_payload = detail.json()
    assert case_payload["total"] == 1
    assert case_payload["items"][0]["has_confirmed_call_off"] is True
    assert call_off_payload["total"] == 1
    assert call_off_payload["items"][0]["call_off_id"] == "calloff-001"
    assert detail_payload["coverage_case"]["case_id"] == "case-001"
    assert detail_payload["call_off"]["call_off_id"] == "calloff-001"
    for payload in (case_payload, call_off_payload, detail_payload):
        rendered = str(payload)
        assert "Synthetic Employee Name" not in rendered
        assert "CODE-staff-001" not in rendered
        assert "sensitive-source-event" not in rendered
        assert "sensitive-idempotency" not in rendered
        assert "staff_mobile_number" not in rendered


def test_case_detail_returns_null_call_off_when_not_confirmed(client, database):
    with database.transaction() as connection:
        insert_case(connection, "case-unconfirmed", state="verifying")

    response = client.get(
        "/coverage-cases/case-unconfirmed",
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["call_off"] is None
    assert response.json()["coverage_case"]["has_confirmed_call_off"] is False


def test_call_off_projection_rejects_mismatched_case_employee_reference(
    client, database
):
    with database.transaction() as connection:
        insert_employee(connection, "staff-original")
        insert_employee(connection, "staff-other")
        insert_shift(connection, "shift-original", "staff-original")
        insert_case(
            connection,
            "case-mismatched",
            state="searching",
            staff_id="staff-original",
            shift_id="shift-original",
        )
        insert_call_off(
            connection,
            call_off_id="calloff-mismatched",
            case_id="case-mismatched",
            staff_id="staff-other",
            shift_id="shift-original",
        )

    response = client.get("/call-offs", headers=SERVICE_HEADERS)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "stored_data_invalid"


def test_call_off_projection_rejects_missing_shift_reference(client, database):
    with database.transaction() as connection:
        insert_employee(connection, "staff-001")
        insert_shift(connection, "shift-001", "staff-001")
        insert_case(
            connection,
            "case-missing-shift",
            state="searching",
            staff_id="staff-001",
            shift_id="shift-001",
        )

    connection = sqlite3.connect(database.path)
    try:
        connection.execute("PRAGMA foreign_keys = OFF")
        connection.execute(
            "UPDATE coverage_cases SET shift_id = ? WHERE case_id = ?",
            ("missing-shift", "case-missing-shift"),
        )
        connection.execute(
            """
            INSERT INTO call_offs (
                call_off_id, case_id, staff_id, shift_id, reason_category,
                confirmed_at, idempotency_key
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "calloff-missing-shift",
                "case-missing-shift",
                "staff-001",
                "missing-shift",
                "illness",
                "2026-12-27T10:05:00Z",
                "sensitive-idempotency-calloff-missing-shift",
            ),
        )
        connection.commit()
    finally:
        connection.close()

    response = client.get("/call-offs", headers=SERVICE_HEADERS)

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "stored_data_invalid"


def test_call_off_list_filters_on_inclusive_confirmation_timestamps(
    client, database
):
    with database.transaction() as connection:
        for index, confirmed_at in enumerate(
            (
                "2026-12-27T10:04:59Z",
                "2026-12-27T10:05:00Z",
                "2026-12-27T10:06:00Z",
            )
        ):
            staff_id = f"staff-{index}"
            shift_id = f"shift-{index}"
            case_id = f"case-{index}"
            insert_employee(connection, staff_id)
            insert_shift(connection, shift_id, staff_id)
            insert_case(
                connection,
                case_id,
                state="searching",
                staff_id=staff_id,
                shift_id=shift_id,
            )
            insert_call_off(
                connection,
                call_off_id=f"calloff-{index}",
                case_id=case_id,
                staff_id=staff_id,
                shift_id=shift_id,
                confirmed_at=confirmed_at,
            )

    response = client.get(
        "/call-offs?confirmed_from=2026-12-27T10:05:00Z"
        "&confirmed_to=2026-12-27T10:06:00Z",
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert {item["call_off_id"] for item in response.json()["items"]} == {
        "calloff-1",
        "calloff-2",
    }


def test_dashboard_reads_are_audited(client, database):
    with database.transaction() as connection:
        insert_case(connection, "case-audited")

    assert client.get("/coverage-cases", headers=SERVICE_HEADERS).status_code == 200
    assert client.get("/call-offs", headers=SERVICE_HEADERS).status_code == 200
    assert (
        client.get(
            "/coverage-cases/case-audited",
            headers=SERVICE_HEADERS,
        ).status_code
        == 200
    )

    with database.transaction() as connection:
        audit_events = connection.execute(
            """
            SELECT actor_role, action, outcome, staff_id
            FROM audit_events
            WHERE action = 'read'
            ORDER BY occurred_at, audit_id
            """
        ).fetchall()
    assert len(audit_events) == 3
    assert all(event["actor_role"] == "service" for event in audit_events)
    assert all(event["outcome"] == "success" for event in audit_events)
    assert [event["staff_id"] for event in audit_events] == [
        None,
        None,
        None,
    ]
