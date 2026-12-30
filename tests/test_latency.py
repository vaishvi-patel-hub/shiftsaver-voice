"""The one-second rule. Functions called mid-call must answer fast on a laptop.
The budget here (150 ms at the 95th percentile) leaves room for ngrok and Retell."""
import time

from tests.conftest import fn

MARIA = {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}
BUDGET_MS = 150


def p95(samples):
    return sorted(samples)[int(len(samples) * 0.95) - 1]


def timed(client, *args, **kw):
    t = time.perf_counter()
    r = fn(client, *args, **kw)
    return r, (time.perf_counter() - t) * 1000


def test_mid_call_functions_answer_within_budget(client):
    v, g, l = [], [], []
    for i in range(30):
        cid = f"lat_{i}"
        v.append(timed(client, "verify_caller", MARIA, call_id=cid)[1])
        g.append(timed(client, "get_shift", {"shift_date": "2027-01-15", "start_time": "07:00"}, call_id=cid)[1])
    for i in range(30):
        l.append(timed(client, "log_call_off", {"reason": "x"}, call_id=f"nobody_{i}")[1])
    for name, samples in (("verify_caller", v), ("get_shift", g), ("log_call_off", l)):
        assert p95(samples) < BUDGET_MS, f"{name} p95 {p95(samples):.0f} ms"


def test_logging_a_call_off_never_waits_for_a_dial(service, dialer):
    """log_call_off itself places no call; main.py schedules dispatch_next as a background task
    that runs after Retell has its answer."""
    call = {"call_id": "c1", "from_number": "+15550100001"}
    service.verify_caller(call, "1001", "1981-02-11", "2357")
    service.get_shift(call, "2027-01-14", "07:00")
    result, calloff_id = service.log_call_off(call, "sick")
    assert result["logged"] and calloff_id
    assert dialer.calls == []


def test_every_contract_function_emits_a_timing_event(client):
    from tests.test_contracts import CONTRACT, contracted_call

    args = {
        "verify_caller": MARIA, "verify_code": {"code": "123456"},
        "get_shift": {"shift_date": "2027-01-14", "start_time": "07:00"},
        "log_call_off": {"reason": "sick"}, "accept_shift": {},
        "decline_shift": {"reason": "busy"}, "check_open_offer": {}, "accept_callback_offer": {},
        "cancel_booking": {"shift_date": "2027-01-14", "start_time": "07:00"},
        "swap_shifts": {"my_shift_date": "2027-01-14", "my_start_time": "07:00",
                        "other_employee_id": "1002", "other_shift_date": "2027-01-15",
                        "other_start_time": "07:00"},
    }
    for name in CONTRACT["x-functions"]:
        contracted_call(client, name, args[name], call_id=f"timing-{name}")
    events = client.get("/api/latency").json()["functions"]
    assert {event["function"] for event in events} == set(CONTRACT["x-functions"])
    assert len(events) == len(CONTRACT["x-functions"])
    assert all(event["duration_ms"] >= 0 and event["call_id"].startswith("timing-") for event in events)


def test_latency_report_uses_nearest_rank_and_filters_witnessed_calls(tmp_path):
    import json
    from scripts.latency_report import from_log, pct, table

    assert pct([1, 2, 3], .5) == 2
    assert pct(list(range(1, 31)), .95) == 29
    path = tmp_path / "events.jsonl"
    path.write_text("\n".join(json.dumps(event) for event in [
        {"kind": "function", "call_id": "witnessed", "function": "get_shift", "duration_ms": 7},
        {"kind": "function", "call_id": "simulation", "function": "get_shift", "duration_ms": 999},
        {"kind": "call_ended", "call_id": "witnessed"}]))
    assert "| `get_shift` | 1 | 7.0 | 7.0 | 7.0 |" in table(from_log(path, {"witnessed"}))
    assert not from_log(path, {"missing"})


def test_benchmark_exercises_successful_paths_and_restores_dependencies():
    from app import main
    from scripts.latency_report import bench

    before = dict(main.app.dependency_overrides)
    data = bench(2)
    assert set(data) == {"verify_caller", "get_shift", "log_call_off"}
    assert all(len(values) == 2 for values in data.values())
    assert main.app.dependency_overrides == before
