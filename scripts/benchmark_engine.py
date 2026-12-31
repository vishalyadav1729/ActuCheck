"""Time the ActuCheck engine on the shipped synthetic sample cases.

This measures the tool only. It does not measure a manual check, so it makes
no time-saved claim: the manual column is left empty for a person to fill in
from a timed manual check of the same files against the same accuracy criteria.

    python scripts/benchmark_engine.py --repeats 5 --output runs/benchmark/engine_timing.md
"""

import argparse
import platform
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ui import service


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats must be at least 1")
    lines = ["# ActuCheck engine timing", "",
             f"Python {platform.python_version()} on {platform.system()} {platform.machine()}. "
             f"{args.repeats} runs per case, full run with reconciliation and all reports written.", "",
             "| Case | Source rows | Result | Median seconds | Slowest seconds | Manual minutes (measure and fill in) |",
             "| --- | --- | --- | --- | --- | --- |"]
    with tempfile.TemporaryDirectory() as folder:
        for key in service.samples():
            request = service.sample_request(key)
            runs = [service.execute(request, folder) for _ in range(args.repeats)]
            seconds = [run.seconds for run in runs]
            data = service.evidence(runs[-1])
            rows = len(data["records"]) if data else 0
            lines.append(f"| {key} | {rows} | {runs[-1].status} | {statistics.median(seconds):.3f} | {max(seconds):.3f} | |")
    lines += ["", "The engine times are measured. No manual time has been measured, so no saving is claimed here."]
    text = "\n".join(lines) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
