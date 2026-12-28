import json
from pathlib import Path

from tests.integration.coverage_fixtures import (
    insert_call_off,
    insert_case,
    insert_employee,
    insert_shift,
)


def test_coverage_case_endpoints_require_a_valid_api_key(client):
    missing_key = client.get("/coverage-cases")
    invalid_key = client.get(
        "/coverage-cases",
        headers={"X-API-Key": "invalid-key"},
    )

    assert missing_key.status_code == 401
    assert invalid_key.status_code == 401
    assert missing_key.json()["error"]["code"] == "unauthorized"


def test_service_and_administrator_keys_can_read_cases_and_call_offs(client):
    service_key = client.get(
        "/coverage-cases",
        headers={"X-API-Key": "test-service-key"},
    )
    administrator_key = client.get(
        "/call-offs",
        headers={"X-API-Key": "test-administrator-key"},
    )

    assert service_key.status_code == 200
    assert administrator_key.status_code == 200


def test_coverage_case_list_rejects_reversed_opened_at_range(client):
    response = client.get(
        "/coverage-cases?opened_from=2026-12-31T00:00:00Z"
        "&opened_to=2026-12-01T00:00:00Z",
        headers={"X-API-Key": "test-service-key"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_coverage_case_detail_returns_not_found_without_disclosing_records(client):
    response = client.get(
        "/coverage-cases/unknown-case",
        headers={"X-API-Key": "test-service-key"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_dashboard_endpoints_are_read_only(client):
    method_not_allowed = client.post(
        "/coverage-cases",
        headers={"X-API-Key": "test-administrator-key"},
        json={},
    )

    assert method_not_allowed.status_code == 405
    assert method_not_allowed.json()["error"]["code"] == "method_not_allowed"


def test_dashboard_openapi_matches_documented_routes_and_security(client):
    contract_path = (
        Path(__file__).parents[2]
        / "specs"
        / "003-caretaker-record-ui"
        / "contracts"
        / "dashboard-api.openapi.json"
    )
    contract = json.loads(contract_path.read_text())
    actual = client.get("/openapi.json").json()

    security_schemes = contract["components"]["securitySchemes"]
    assert security_schemes["ApiKeyAuth"]["name"] == "X-API-Key"
    for path, contract_path_item in contract["paths"].items():
        assert path in actual["paths"]
        operation = actual["paths"][path]["get"]
        assert operation["operationId"] == contract_path_item["get"]["operationId"]
        assert any(
            "ApiKeyAuth" in requirement
            for requirement in operation.get("security", [])
        )
        contract_parameters = {
            (parameter["name"], parameter["in"])
            for parameter in contract_path_item["get"].get("parameters", [])
        }
        actual_parameters = {
            (parameter["name"], parameter["in"])
            for parameter in operation.get("parameters", [])
        }
        assert contract_parameters.issubset(actual_parameters)
        for status_code in contract_path_item["get"]["responses"]:
            assert status_code in operation["responses"]
        contract_schema = contract_path_item["get"]["responses"]["200"][
            "content"
        ]["application/json"]["schema"]
        actual_schema = operation["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        if "$ref" in actual_schema:
            schema_name = actual_schema["$ref"].rsplit("/", 1)[-1]
            actual_schema = actual["components"]["schemas"][schema_name]
        assert set(contract_schema.get("required", ())).issubset(
            actual_schema.get("required", ())
        )
        assert set(contract_schema.get("properties", ())).issubset(
            actual_schema.get("properties", ())
        )


def test_dashboard_contract_responses_redact_sensitive_fields(client, database):
    with database.transaction() as connection:
        insert_employee(connection, "staff-001")
        connection.execute(
            "UPDATE employees SET staff_mobile_number = ? WHERE staff_id = ?",
            ("+12025550123", "staff-001"),
        )
        insert_shift(connection, "shift-001", "staff-001")
        insert_case(
            connection,
            "case-filled",
            state="filled",
            staff_id="staff-001",
            shift_id="shift-001",
        )
        insert_call_off(
            connection,
            call_off_id="calloff-001",
            case_id="case-filled",
            staff_id="staff-001",
            shift_id="shift-001",
        )
        insert_case(
            connection,
            "case-escalated",
            state="escalated",
            escalation_reason="private escalation detail",
        )

    headers = {"X-API-Key": "test-service-key"}
    call_offs = client.get("/call-offs", headers=headers)
    case_detail = client.get(
        "/coverage-cases/case-escalated",
        headers=headers,
    )

    assert call_offs.status_code == case_detail.status_code == 200
    assert call_offs.json()["items"][0]["call_off_id"] == "calloff-001"
    assert case_detail.json()["coverage_case"]["escalation_required"] is True
    assert case_detail.json()["call_off"] is None
    for response in (call_offs, case_detail):
        for sensitive_value in (
            "sensitive-source-event",
            "sensitive-idempotency",
            "private escalation detail",
            "Synthetic Employee Name",
            "CODE-staff-001",
            "+12025550123",
        ):
            assert sensitive_value not in response.text
