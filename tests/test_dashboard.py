import re
from html.parser import HTMLParser
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def dashboard(monkeypatch):
    staff = [{"id": "S001", "first_name": "Maria", "last_name": "Lopez", "phone": "+15550100001"},
             {"id": "S002", "first_name": "James", "last_name": "Smith", "phone": "+15550100002"}]
    for person in staff:
        person.update(units=["Memory Care"], certifications=[], role="CNA", status="active", notes="")
    shifts = [{"id": "SH1", "unit": "Memory Care", "start": "2026-12-29T07:00:00-05:00"},
              {"id": "SH2", "unit": "Assisted Living", "start": "2026-12-29T07:00:00-05:00"}]
    state = {"escalations": [], "calls": {
        "in": {"call_id": "in", "direction": "inbound", "from_number": staff[0]["phone"]},
        "out": {"call_id": "out", "direction": "outbound", "staff_id": "S002"}},
        "calloffs": {}, "offers": {}}
    for i, status in enumerate(("open", "filled"), start=1):
        call_id = f"offer{i}"
        state["calloffs"][str(i)] = {
            "id": str(i), "shift_id": f"SH{i}", "status": status, "called_off_by": f"S00{i}",
            "filled_by": "S001" if status == "filled" else None,
            "logged_at": "2026-12-29T00:00:00-05:00", "ranked": [], "excluded": [],
            "offer_call_ids": [call_id]}
        state["offers"][call_id] = {"rank": 1, "name": "Candidate", "outcome": "pending",
                                    "detail": "", "placed_at": "2026-12-29T00:00:00-05:00",
                                    "call_id": call_id}
    data = {"/api/state": state, "/api/staff": staff, "/api/shifts": shifts}
    monkeypatch.setattr(httpx, "get", lambda url, **kwargs: httpx.Response(200, json=data[httpx.URL(url).path]))
    return AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard/app.py"), default_timeout=20)


def tiles(app):
    assert not app.exception, app.exception
    return dict(re.findall(r'<div class="label">(.*?)</div><div class="value">(.*?)</div>',
                           "".join(m.value for m in app.markdown)))


def test_transcript_sync_button_reports_success_and_failure(dashboard, monkeypatch):
    dashboard.session_state["nav"] = ":material/call: Call transcripts"
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: httpx.Response(
        200, request=httpx.Request("POST", url),
        json={"synced": 2, "transcripts": 1, "not_returned": 0, "has_more": False, "remaining_local": 0}))
    dashboard.run()
    dashboard.button(key="call_sync").click().run()
    assert "Synced 2 calls; 1 transcripts available." in dashboard.success[0].value
    monkeypatch.setattr(httpx, "post", lambda url, **kwargs: httpx.Response(
        502, request=httpx.Request("POST", url), json={"detail": "Provider unavailable"}))
    dashboard.button(key="call_sync").click().run()
    assert "Provider unavailable" in dashboard.error[0].value
    assert not dashboard.exception


def test_calloff_tiles_follow_filters_and_reset(dashboard):
    dashboard.run()
    assert tiles(dashboard) == {"Total call-offs": "2", "Filled": "1", "Open": "1",
                                "Fill rate": "50%"}
    dashboard.checkbox(key="co_status_open").uncheck().run()
    assert tiles(dashboard) == {"Total call-offs": "1", "Filled": "1", "Open": "0",
                                "Fill rate": "100%"}
    dashboard.text_input(key="co_emp").set_value("nobody").run()
    assert tiles(dashboard) == {"Total call-offs": "0", "Filled": "0", "Open": "0",
                                "Fill rate": "\u2014"}
    dashboard.button(key="co_reset").click().run()
    assert tiles(dashboard)["Total call-offs"] == "2"
    assert tiles(dashboard)["Fill rate"] == "50%"


def test_transcript_tiles_follow_combined_filters_and_reset(dashboard):
    dashboard.session_state["nav"] = ":material/call: Call transcripts"
    dashboard.run()
    assert tiles(dashboard) == {"Total calls": "2", "Outbound": "1", "Inbound": "1"}
    dashboard.selectbox(key="call_type").select("Outbound calls").run()
    assert tiles(dashboard) == {"Total calls": "1", "Outbound": "1", "Inbound": "0"}
    dashboard.selectbox(key="call_caller").select("Maria Lopez").run()
    assert tiles(dashboard) == {"Total calls": "0", "Outbound": "0", "Inbound": "0"}
    dashboard.button(key="call_reset").click().run()
    assert tiles(dashboard) == {"Total calls": "2", "Outbound": "1", "Inbound": "1"}


def test_calloff_unit_dropdown_and_reset(dashboard):
    dashboard.run()
    unit = dashboard.selectbox(key="co_unit")
    assert unit.label == "Unit"
    assert unit.options == ["All units", "Assisted Living", "Memory Care"]
    unit.select("Memory Care").run()
    assert tiles(dashboard)["Total call-offs"] == "1"
    assert tiles(dashboard)["Open"] == "1"
    dashboard.selectbox(key="co_unit").select("Assisted Living").run()
    assert tiles(dashboard)["Filled"] == "1"
    dashboard.button(key="co_reset").click().run()
    assert dashboard.selectbox(key="co_unit").value == "All units"
    assert tiles(dashboard)["Total call-offs"] == "2"


def test_transcripts_expand_and_collapse_filtered_calls(dashboard):
    dashboard.session_state["nav"] = ":material/call: Call transcripts"
    dashboard.run()
    assert all(not e.proto.expanded for e in dashboard.expander)
    dashboard.button(key="call_expand_all").click().run()
    assert len(dashboard.expander) == 2
    assert all(e.proto.expanded for e in dashboard.expander)
    dashboard.selectbox(key="call_type").select("Inbound calls").run()
    assert len(dashboard.expander) == 1 and dashboard.expander[0].proto.expanded
    dashboard.button(key="call_collapse_all").click().run()
    assert not dashboard.expander[0].proto.expanded
    assert not dashboard.exception, dashboard.exception


@pytest.mark.parametrize("page,keys", [
    (":material/assignment: Call-offs", ["co_emp", "co_text"]),
    (":material/call: Call transcripts", ["call_q"]),
    (":material/groups: Roster", ["roster_q"]),
])
def test_text_filters_commit_after_typing_pause(dashboard, page, keys):
    dashboard.session_state["nav"] = page
    dashboard.run()
    assert not dashboard.exception, dashboard.exception
    for key in keys:
        assert dashboard.text_input(key=key).proto.live_debounce_ms == 250


def test_backend_calloff_ranking_and_ended_transcript_render_in_dashboard(client, monkeypatch):
    """Real handlers/store feed the UI; fake only the external phone, not API payloads."""
    from time import perf_counter

    from tests.test_flow import call_off, webhook

    monkeypatch.setattr(httpx, "get", lambda url, **kwargs: client.get(httpx.URL(url).path))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard/app.py"),
                            default_timeout=5).run()
    assert tiles(app)["Total call-offs"] == "0"
    result = call_off(client)
    transcript = "User: Hello? Agent: Maple & Grove.\nUser: I can't make it."
    ended = perf_counter()
    assert webhook(client, "call_ended", "inbound_1", transcript=transcript).status_code == 204
    app.run()
    render_seconds = perf_counter() - ended
    assert tiles(app)["Total call-offs"] == "1"
    ranked = next(frame.value for frame in app.dataframe if "Why" in frame.value.columns)
    assert ranked.iloc[0]["Name"] == "Noor Haddad"
    assert ranked["Why"].str.contains("rest").any()
    assert result["calloff_id"] in client.get("/api/state").json()["calloffs"]
    assert render_seconds + 3 < 5, f"Rendering plus worst-case polling delay: {render_seconds + 3:.2f}s"
    app.session_state["nav"] = ":material/call: Call transcripts"
    app.run()
    assert not app.exception
    rendered_transcript = next(
        markdown.value for markdown in app.markdown if "<strong>User:</strong>" in markdown.value
    )
    assert "color: #000" in rendered_transcript
    assert rendered_transcript.count('<div style="margin-bottom: 1em;">') == 3
    assert rendered_transcript.count("<br>") == 3

    class TranscriptText(HTMLParser):
        def __init__(self):
            super().__init__()
            self.parts = []

        def handle_data(self, data):
            self.parts.append(data)

    text = TranscriptText()
    text.feed(rendered_transcript)
    assert "".join(text.parts) == transcript
    app.session_state["nav"] = ":material/sms: Text messages"
    app.run()
    assert not app.exception
    messages = app.dataframe[0].value
    confirmation = messages.loc[messages["Message Type"] == "calloff_confirmation", "Message"].iloc[0]
    assert f"Your confirmation code is {result['confirmation_code']}." in confirmation
