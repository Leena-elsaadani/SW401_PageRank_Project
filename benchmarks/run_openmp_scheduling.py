#!/usr/bin/env python3
"""Compare OpenMP static, dynamic, and guided schedules on one graph."""

import argparse
import csv
import datetime as dt
import statistics
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULES = ("static", "dynamic", "guided")
CHUNKS = (1, 8, 64, 256)


def compile_harness(output: Path, compiler: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        compiler, "-std=c++17", "-O3", "-DNDEBUG", "-fopenmp",
        str(ROOT / "src/sequential/graph.cpp"), str(ROOT / "src/sequential/pagerank.cpp"),
        str(ROOT / "src/openmp/pagerank_omp.cpp"), str(ROOT / "benchmarks/performance_harness.cpp"),
        "-I", str(ROOT / "src"), "-I", str(ROOT / "src/sequential"),
        "-I", str(ROOT / "src/openmp"), "-o", str(output),
    ], cwd=ROOT, check=True)


def values_from(command: list[str]) -> dict[str, str]:
    result = subprocess.run(command, cwd=ROOT, check=True, text=True, capture_output=True)
    return dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--tolerance", type=float, default=1e-6)
    parser.add_argument("--max-iter", type=int, default=100)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--compiler", default="g++")
    parser.add_argument("--schedules", nargs="+", choices=SCHEDULES, default=list(SCHEDULES))
    parser.add_argument("--chunks", nargs="+", type=int, default=list(CHUNKS))
    args = parser.parse_args()
    if args.threads <= 0 or args.repetitions < 3 or args.tolerance <= 0 or args.max_iter <= 0:
        parser.error("threads/tolerance/max-iter must be positive and repetitions must be at least 3")
    if any(chunk <= 0 for chunk in args.chunks):
        parser.error("chunks must be positive")
    graph = args.graph.resolve()
    if not graph.is_file(): parser.error(f"graph does not exist: {graph}")
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = (args.output_dir or ROOT / "results/openmp_scheduling" / run_id).resolve()
    out.mkdir(parents=True, exist_ok=False)
    program = ROOT / "build/openmp_scheduling/performance_harness"
    compile_harness(program, args.compiler)

    fields = ["schedule", "chunk", "threads", "repetition", "solver_seconds",
              "sequential_seconds", "speedup", "efficiency", "iterations",
              "max_abs_difference", "rank_sum", "correctness", "command"]
    rows: list[dict[str, object]] = []
    with (out / "raw_runs.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for schedule in args.schedules:
            for chunk in args.chunks:
                for repetition in range(1, args.repetitions + 1):
                    cmd = [str(program), "openmp", str(graph), "0.85", str(args.tolerance),
                           str(args.max_iter), str(args.threads), "1e-6", schedule, str(chunk)]
                    result = values_from(cmd)
                    solver = float(result["solver_seconds"])
                    reference = float(result["verification_seconds"])
                    difference = float(result["max_abs_difference"])
                    rank_sum = float(result["rank_sum"])
                    correct = (result["iteration_counts_match"] == "true" and
                               result["numerical_consistency"] == "true" and
                               abs(rank_sum - 1.0) <= max(1e-8, 10 * args.tolerance))
                    row = {"schedule": schedule, "chunk": chunk, "threads": args.threads,
                           "repetition": repetition, "solver_seconds": solver,
                           "sequential_seconds": reference, "speedup": reference / solver,
                           "efficiency": reference / solver / args.threads,
                           "iterations": result["solver_iterations"],
                           "max_abs_difference": difference, "rank_sum": rank_sum,
                           "correctness": "pass" if correct else "fail", "command": " ".join(cmd)}
                    writer.writerow(row)
                    stream.flush()
                    rows.append(row)
                    print(f"{schedule} chunk={chunk} run={repetition}: {solver:.6f}s "
                          f"maxdiff={difference:.3e} {'PASS' if correct else 'FAIL'}")
                    if not correct: raise RuntimeError(f"schedule correctness failed: {row}")

    summary = []
    for schedule in args.schedules:
        for chunk in args.chunks:
            group = [r for r in rows if r["schedule"] == schedule and r["chunk"] == chunk]
            summary.append({"schedule": schedule, "chunk": chunk, "threads": args.threads,
                            "median_solver_seconds": statistics.median(float(r["solver_seconds"]) for r in group),
                            "median_speedup": statistics.median(float(r["speedup"]) for r in group),
                            "median_efficiency": statistics.median(float(r["efficiency"]) for r in group),
                            "runs": len(group), "correctness": "pass"})
    with (out / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    print(f"raw={out / 'raw_runs.csv'}\nsummary={out / 'summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
