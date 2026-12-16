"""Measure each local stage and assert outcomes, excluding fixture creation."""

import json
import platform
from collections import defaultdict
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import duckdb

from bridge.catalog import assess, scan
from bridge.demo import generate
from bridge.pricing import execute, inputs, reconcile, reference


def measure(folder, repeats=5):
    generate(folder)
    sources = {
        p.name: p.read_bytes() for p in folder.iterdir() if p.name != "expected.csv"
    }
    ledger = reference((folder / "expected.csv").read_bytes())
    name = "Distributor_Pricing.xlsx"
    timings = defaultdict(list)

    def timed(stage, fn, *args):
        start = perf_counter()
        value = fn(*args)
        timings[stage].append(round(1000 * (perf_counter() - start), 2))
        return value

    for _ in range(repeats):
        files = timed("scan", lambda: {k: scan(k, v) for k, v in sources.items()})
        profile = files[name]
        profile["meta"] = dict.fromkeys(profile["meta"], "benchmark")
        assess(files)
        rows, rules = timed("read_pricing", inputs, sources[name], profile)
        for inject in (True, False):
            actual, _, _ = timed("stage_and_sql", execute, rows, rules, inject)
            result = timed("reconcile", reconcile, ledger, actual)
            if inject:
                assert (
                    float(result["variance"]) == -150000
                    and len(result["exceptions"]) == 150
                    and not result["passed"]
                )
            else:
                assert result["passed"] and len(actual) == 880
    patterns = [p for f in files.values() for s in f["sheets"] for p in s["patterns"]]
    return dict(
        python=platform.python_version(),
        duckdb=duckdb.__version__,
        platform=platform.system() + " " + platform.machine(),
        files=len(files),
        orders=len(rows),
        formulas=sum(p["count"] for p in patterns),
        translated=sum(p["count"] for p in patterns if p["sql"]),
        matched=len(actual) - len(result["exceptions"]),
        median_ms={k: median(v) for k, v in timings.items()},
        samples_ms=timings,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as path:
        print(json.dumps(measure(Path(path)), indent=2))
