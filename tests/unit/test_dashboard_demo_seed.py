from shiftsaver_voice_api.database.connection import Database
from scripts.seed_dashboard_demo import seed_dashboard_demo


def test_demo_seed_adds_cases_for_every_state_and_confirmed_call_offs(
    settings, client
):
    assert seed_dashboard_demo(settings) == (6, 2)

    database = Database(settings.database_path)
    with database.transaction() as connection:
        states = connection.execute(
            """
            SELECT state, count(*) AS total
            FROM coverage_cases
            WHERE case_id LIKE 'demo-dashboard-%'
            GROUP BY state
            """
        ).fetchall()
        call_off_count = connection.execute(
            """
            SELECT count(*) AS total
            FROM call_offs
            WHERE call_off_id LIKE 'demo-dashboard-%'
            """
        ).fetchone()["total"]

    assert {row["state"] for row in states} == {
        "verifying",
        "needs_review",
        "searching",
        "offering",
        "filled",
        "escalated",
    }
    assert sum(row["total"] for row in states) == 6
    assert call_off_count == 2

    case_response = client.get(
        "/coverage-cases",
        headers={"X-API-Key": settings.service_api_key},
    )
    call_off_response = client.get(
        "/call-offs",
        headers={"X-API-Key": settings.service_api_key},
    )
    assert case_response.status_code == 200
    assert case_response.json()["total"] == 6
    assert call_off_response.status_code == 200
    assert call_off_response.json()["total"] == 2


def test_demo_seed_refuses_duplicate_inserts(settings):
    seed_dashboard_demo(settings)

    try:
        seed_dashboard_demo(settings)
    except ValueError as error:
        assert "already exist" in str(error)
    else:
        raise AssertionError("A second seed run must not duplicate demo data.")
