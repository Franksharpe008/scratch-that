"""Measure a complete saved change through a flushed local report. No network or client data."""

import argparse
import json
import math
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--runs", type=int, default=60)
cli.add_argument(
    "--skill",
    type=Path,
    default=Path(__file__).resolve().parents[1] / "skills/scratch-that",
)
cli.add_argument("--uv", action="store_true")
args = cli.parse_args()
if not 2 <= args.runs <= 1000:
    cli.error("use 2 to 1000 runs")
skill = args.skill.resolve()
cmd = (["uv", "run", "--script"] if args.uv else [sys.executable]) + [
    str(skill / "scripts/check.py"),
    "--demo",
    "stale",
    "--json",
]
demo = skill / "assets/demo"
samples = [(demo / name).read_bytes() for name in ("stale.xlsx", "fixed.xlsx")]
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "quote.pdf").write_bytes((demo / "quote.pdf").read_bytes())
    path = folder / "stale.xlsx"
    cmd += ["--root", tmp]
    references = []
    for data, code in zip(samples, (1, 0)):
        path.write_bytes(data)
        ref = subprocess.run(cmd, capture_output=True, check=False, timeout=60)
        if ref.returncode != code:
            raise RuntimeError(ref.stderr or ref.stdout)
        references.append(json.loads(ref.stdout))
    times = []
    start = time.perf_counter_ns()
    with subprocess.Popen(cmd + ["--watch"], stdout=subprocess.PIPE) as p:
        try:

            def report():
                return json.loads(p.stdout.readline())

            if report() != references[1]:
                raise RuntimeError("initial mismatch")
            startup = (time.perf_counter_ns() - start) / 1e6
            for i in range(args.runs):
                scratch = folder / "saving.xlsx"
                scratch.write_bytes(samples[i % 2])
                start = time.perf_counter_ns()
                scratch.replace(path)
                answer = report()
                elapsed = (time.perf_counter_ns() - start) / 1e6
                if answer != references[i % 2]:
                    raise RuntimeError(f"report {i} diverged")
                times.append(elapsed)
        finally:
            if p.poll() is None:
                p.terminate()
    print(
        json.dumps(
            {
                "runs": len(times),
                "startup_ms": round(startup, 2),
                "median_ms": round(statistics.median(times), 2),
                "p95_ms": round(sorted(times)[math.ceil(len(times) * 0.95) - 1], 2),
                "max_ms": round(max(times), 2),
                "matched": len(times),
            }
        )
    )
