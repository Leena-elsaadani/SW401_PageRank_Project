#!/usr/bin/env python3
"""Run repeated thread-pool PageRank measurements and write auditable CSVs."""

import argparse
import csv
import datetime as dt
import math
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THREADS = (1, 2, 4, 8)


def compile_harness(output: Path, compiler: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        compiler, "-std=c++17", "-O3", "-DNDEBUG",
        str(ROOT / "src/sequential/graph.cpp"),
        str(ROOT / "src/sequential/pagerank.cpp"),
        str(ROOT / "src/threadpool/thread_pool.cpp"),
        str(ROOT / "src/threadpool/pagerank_threadpool.cpp"),
        str(ROOT / "src/threadpool/main.cpp"), "-pthread",
        "-I", str(ROOT / "src/sequential"), "-o", str(output),
    ], cwd=ROOT, check=True)


def parse_run(program: Path, graph: Path, threads: int, tolerance: float,
              max_iter: int) -> dict[str, float | int]:
    completed = subprocess.run([
        str(program), "--graph", str(graph), "--threads", str(threads),
        "--tol", str(tolerance), "--max-iter", str(max_iter),
    ], cwd=ROOT, check=True, text=True, capture_output=True)
    values = dict(line.split("=", 1) for line in completed.stdout.splitlines() if "=" in line)
    expected = ("nodes", "edges", "iterations", "rank_sum", "solver_seconds",
                "sequential_seconds", "max_abs_difference")
    if any(key not in values for key in expected):
        raise RuntimeError(f"Incomplete harness output: {completed.stdout}")
    return {"nodes": int(values["nodes"]), "edges": int(values["edges"]),
            "iterations": int(values["iterations"]), "rank_sum": float(values["rank_sum"]),
            "threadpool_seconds": float(values["solver_seconds"]),
            "sequential_seconds": float(values["sequential_seconds"]),
            "max_abs_difference": float(values["max_abs_difference"])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--tolerance", type=float, default=1e-6)
    parser.add_argument("--max-iter", type=int, default=100)
    parser.add_argument("--comparison-tolerance", type=float, default=1e-6)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--compiler", default="g++")
    args = parser.parse_args()
    if args.repetitions < 3 or args.tolerance <= 0 or args.max_iter <= 0 or args.comparison_tolerance <= 0:
        parser.error("use at least 3 repetitions and positive tolerances/max iterations")
    graph = args.graph.resolve()
    if not graph.is_file(): parser.error(f"graph does not exist: {graph}")
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = (args.output_dir or ROOT / "results/threadpool" / run_id).resolve()
    out.mkdir(parents=True, exist_ok=False)
    program = ROOT / "build/threadpool/threadpool_pagerank"
    compile_harness(program, args.compiler)

    raw_fields = ["run_id", "graph", "threads", "repetition", "nodes", "edges", "iterations",
                  "sequential_seconds", "threadpool_seconds", "speedup", "efficiency",
                  "max_abs_difference", "rank_sum", "correctness"]
    rows: list[dict[str, object]] = []
    with (out / "raw_runs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=raw_fields)
        writer.writeheader()
        for workers in THREADS:
            for repeat in range(1, args.repetitions + 1):
                item = parse_run(program, graph, workers, args.tolerance, args.max_iter)
                pool_seconds = float(item["threadpool_seconds"])
                sequential_seconds = float(item["sequential_seconds"])
                difference = float(item["max_abs_difference"])
                rank_sum = float(item["rank_sum"])
                correct = (math.isfinite(pool_seconds) and pool_seconds > 0 and
                           difference <= args.comparison_tolerance and
                           abs(rank_sum - 1.0) <= max(1e-8, 10 * args.tolerance))
                row: dict[str, object] = {
                    "run_id": run_id, "graph": str(graph), "threads": workers,
                    "repetition": repeat, **item,
                    "speedup": sequential_seconds / pool_seconds,
                    "efficiency": sequential_seconds / pool_seconds / workers,
                    "correctness": "pass" if correct else "fail",
                }
                writer.writerow(row)
                stream.flush()
                rows.append(row)
                print(f"threads={workers} run={repeat} pool_s={pool_seconds:.6f} "
                      f"seq_s={sequential_seconds:.6f} max_diff={difference:.3e}")
                if not correct: raise RuntimeError(f"correctness failed: {row}")

    sequential_median = statistics.median(float(r["sequential_seconds"]) for r in rows)
    pool_medians = {p: statistics.median(float(r["threadpool_seconds"]) for r in rows if int(r["threads"]) == p)
                    for p in THREADS}
    speedups = {p: sequential_median / pool_medians[p] for p in THREADS}
    p2_speedup = speedups[2]
    serial_fraction = (1 / p2_speedup - 1 / 2) / (1 - 1 / 2)
    summary_fields = ["threads", "sequential_median_seconds", "threadpool_median_seconds", "speedup",
                      "efficiency", "karp_flatt_serial_fraction_from_p2", "serial_fraction_status",
                      "amdahl_speedup_from_p2", "gustafson_speedup_from_p2"]
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=summary_fields)
        writer.writeheader()
        for p in THREADS:
            writer.writerow({
                "threads": p, "sequential_median_seconds": sequential_median,
                "threadpool_median_seconds": pool_medians[p], "speedup": speedups[p],
                "efficiency": speedups[p] / p,
                "karp_flatt_serial_fraction_from_p2": serial_fraction,
                "serial_fraction_status": "valid" if 0 <= serial_fraction <= 1 else "out_of_range",
                "amdahl_speedup_from_p2": 1 / (serial_fraction + (1 - serial_fraction) / p),
                "gustafson_speedup_from_p2": p - serial_fraction * (p - 1),
            })
    print(f"raw={out / 'raw_runs.csv'}\nsummary={out / 'summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
