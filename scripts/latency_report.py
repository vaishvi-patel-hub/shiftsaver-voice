"""p50 / p95 latency of the mid-call functions.

  python scripts/latency_report.py            read data/state/call_events.jsonl (real calls)
  python scripts/latency_report.py --bench    time an in-process run on throwaway data

Prints a markdown table you can paste into the README.
"""
import argparse
import json
import math
import sys
import tempfile
from datetime import timedelta
from collections import defaultdict
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def pct(samples, q):
    if not samples or not 0 < q <= 1:
        raise ValueError("Percentiles require samples and 0 < q <= 1")
    s = sorted(samples)
    return s[math.ceil(q * len(s)) - 1]


def table(by_name: dict) -> str:
    rows = ["| Function | Calls | p50 (ms) | p95 (ms) | Max (ms) |", "|---|---|---|---|---|"]
    for name, xs in sorted(by_name.items()):
        rows.append(f"| `{name}` | {len(xs)} | {pct(xs, .5):.1f} | {pct(xs, .95):.1f} | {max(xs):.1f} |")
    return "\n".join(rows)


def from_log(path: Path, call_ids: Optional[set[str]] = None) -> dict:
    by = defaultdict(list)
    for line in path.read_text().splitlines():
        e = json.loads(line)
        if e.get("kind") == "function" and (call_ids is None or e.get("call_id") in call_ids):
            by[e["function"]].append(e["duration_ms"])
    return by


def bench(n: int = 40) -> dict:
    from fastapi.testclient import TestClient

    from app import main
    from app.config import settings
    from app.service import ShiftService
    from app.store import Store

    previous = main.app.dependency_overrides.get(main.get_service)
    with tempfile.TemporaryDirectory() as state:
        store = Store(settings.data_dir, Path(state), settings.timezone)
        svc = ShiftService(store, settings.ranking, settings.policy, lambda *a, **kw: "bench_out")
        main.app.dependency_overrides[main.get_service] = lambda: svc
        tomorrow = (store.anchor + timedelta(days=1)).isoformat()
        try:
            with TestClient(main.app) as client:
                for i in range(n):
                    call = {"call_id": f"bench_{i}", "from_number": store.staff_by_id("S001").phone}
                    for name, flag, args in (
                        ("verify_caller", "verified", {"employee_id": "1001", "date_of_birth": "1981-02-11", "pin": "2357"}),
                        ("get_shift", "found", {"shift_date": tomorrow, "start_time": "07:00"}),
                        ("log_call_off", "logged", {"reason": "sick"})):
                        response = client.post(f"/functions/{name}", json={"name": name, "args": args, "call": call})
                        response.raise_for_status()
                        if not response.json().get(flag):
                            raise RuntimeError(f"Benchmark {name} did not complete its successful path")
            return from_log(store.events_file)
        finally:
            if previous is None:
                main.app.dependency_overrides.pop(main.get_service, None)
            else:
                main.app.dependency_overrides[main.get_service] = previous


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--log", default=str(ROOT / "data/state/call_events.jsonl"))
    ap.add_argument("--call-id", action="append", help="Only include this witnessed call ID; repeat as needed")
    ap.add_argument("--output", type=Path, help="Save the labeled Markdown table")
    a = ap.parse_args()
    if a.bench and a.call_id:
        ap.error("--call-id cannot be combined with --bench")
    data = bench() if a.bench else from_log(Path(a.log), set(a.call_id) if a.call_id else None)
    if not data:
        sys.exit("No function timings found for the selected calls.")
    label = ("Local in-process benchmark; NOT live-call evidence." if a.bench else
             "Recorded backend function timings; excludes audio, network ingress and provider processing.")
    scope = f"\n\nCall IDs: {', '.join(a.call_id)}" if a.call_id else ""
    report = f"{label}{scope}\n\n{table(data)}"
    if a.output:
        a.output.write_text(report + "\n")
    print(report)
