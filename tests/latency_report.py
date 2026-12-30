import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import mean

from tests.test_latency import p50, p95


def main():
    """Calculate p50 and p95 backend latency from data/state/call_events.jsonl and write it to a md table."""
    parser = argparse.ArgumentParser(description="Write an API latency report to API_LATENCY.md.")
    parser.add_argument("log", help="Path to the JSONL log")
    parser.add_argument("--exclude-test", action="store_true")
    args = parser.parse_args()

    samples = defaultdict(list)
    with open(args.log, encoding="utf-8-sig") as log:
        for number, line in enumerate(log, 1):
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("kind") != "function":
                continue
            if args.exclude_test and event.get("call_id") == "test_call":
                continue

            name, ms = event["function"], event["duration_ms"]
            if not isinstance(name, str) or not name.strip():
                parser.error(f"Invalid function name on line {number}")
            if type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0:
                parser.error(f"Invalid duration on line {number}")
            samples[name].append(ms)

    if not samples:
        parser.error("No function timings found.")

    lines = [
        "# API latency",
        "",
        "| Function | Calls | p50 (ms) | p95 (ms) | Mean (ms) | Max (ms) |",
        "|:---|---:|---:|---:|---:|---:|",
    ]
    for name, times in sorted(samples.items()):
        lines.append(f"| `{name}` | {len(times)} | {p50(times):.3f} | {p95(times):.3f} | "
                     f"{mean(times):.3f} | {max(times):.3f} |")

    report = Path(__file__).resolve().parents[1] / "API_LATENCY.md"
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {report}")


if __name__ == "__main__":
    main()
