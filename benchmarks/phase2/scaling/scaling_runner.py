#!/usr/bin/env python3
"""Run Phase 2 MPI strong/weak scaling experiments and record raw results.

Experiments
-----------
strong  Fixed input, MPI with P = 1, 2, 4, 8 processes. By default the same
        input is also run with the Phase 1 harness (sequential, OpenMP with
        1/2/4/8 threads) inside the same session and parameters, which gives
        the required MPI vs Sequential/OpenMP comparison.
weak    One input per P from a make_weak_scaling_datasets manifest, so each
        rank receives approximately the same number of edges.

Every attempt (verification, warm-up, measured) becomes one row in
raw_runs.csv; rows are flushed to disk immediately. Plots and summaries are
derived only from that file by analyze_scaling.py. Nothing is synthesised.

The MPI executable contract (CLI flags and key=value output) is documented in
benchmarks/phase2/scaling/README.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import shlex
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCALING_DIR = Path(__file__).resolve().parent
ROOT = SCALING_DIR.parents[2]
sys.path.insert(0, str(ROOT / "benchmarks"))

# Reuse the Phase 1 runner's environment helpers instead of duplicating them.
from run_performance import (  # noqa: E402
    atomic_write_json,
    available_memory_bytes,
    cpu_model,
    git_metadata,
    lscpu_values,
    make_run_directory,
    physical_core_count,
    sha256_file,
    unique_run_id,
    utc_now,
)

DEFAULT_PROCESSES = (1, 2, 4, 8)
DEFAULT_DAMPING = 0.85
DEFAULT_TOLERANCE = 1e-6  # Phase 1 benchmark value, kept for a fair comparison
DEFAULT_MAX_ITERATIONS = 100
DEFAULT_COMPARISON_TOLERANCE = 1e-6
DEFAULT_REPETITIONS = 5
DEFAULT_SEED = 4013
DEFAULT_TIMEOUT_SECONDS = 3600
DEFAULT_MEMORY_FACTOR = 2.5  # bytes of RSS per input byte per process (heuristic)
MEMORY_RESERVE_BYTES = 1024**3

MPI_REQUIRED_KEYS = (
    "processes",
    "nodes",
    "edges",
    "iterations",
    "error",
    "converged",
    "rank_sum",
    "solver_seconds",
)
MPI_OPTIONAL_KEYS = (
    "load_seconds",
    "partition_seconds",
    "communication_seconds",
    "computation_seconds",
    "local_edges_min",
    "local_edges_max",
    "ghost_vertices_total",
    "peak_rss_kib",
    "max_abs_difference",
)

RAW_FIELDS = (
    "experiment",
    "implementation",
    "processes",
    "threads",
    "dataset_id",
    "dataset_path",
    "dataset_bytes",
    "dataset_sha256",
    "nodes",
    "edges",
    "phase",
    "repetition",
    "execution_order",
    "run_id",
    "timestamp_utc",
    "damping",
    "tolerance",
    "max_iterations",
    "iterations",
    "error",
    "converged",
    "rank_sum",
    "rank_sum_valid",
    "elapsed_seconds",
    "process_wall_seconds",
    "load_seconds",
    "partition_seconds",
    "communication_seconds",
    "computation_seconds",
    "local_edges_min",
    "local_edges_max",
    "ghost_vertices_total",
    "peak_rss_kib",
    "verification",
    "correctness_error",
    "comparison_tolerance",
    "outcome",
    "exit_status",
    "host",
    "compiler",
    "mpi_version",
    "command",
    "log_path",
    "notes",
)


@dataclass
class Dataset:
    dataset_id: str
    path: Path
    processes: int | None = None  # set for weak-scaling inputs
    manifest_entry: dict[str, Any] = field(default_factory=dict)
    bytes: int = 0
    sha256: str = ""


@dataclass
class Config:
    implementation: str  # mpi | sequential | openmp
    units: int  # MPI processes or OpenMP threads
    dataset: Dataset

    @property
    def processes(self) -> int:
        return self.units if self.implementation == "mpi" else 1

    @property
    def threads(self) -> int:
        return 1 if self.implementation in ("mpi", "sequential") else self.units

    @property
    def key(self) -> str:
        return f"{self.dataset.dataset_id}_{self.implementation}_{self.units}"


def relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def parse_int_list(text: str) -> list[int]:
    values = sorted({int(item) for item in text.split(",") if item.strip()})
    if not values or values[0] <= 0:
        raise argparse.ArgumentTypeError("expected a comma-separated list of positive integers")
    return values


def parse_key_values(output: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def is_true(value: str | None) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes")


def rank_sum_valid(rank_sum: float, tolerance: float) -> bool:
    # Same acceptance rule as benchmarks/performance_harness.cpp.
    return abs(rank_sum - 1.0) <= max(10.0 * tolerance, 1e-8)


def command_output(command: list[str]) -> str:
    try:
        result = subprocess.run(command, check=False, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10)
        return result.stdout.strip().splitlines()[0] if result.stdout.strip() else "unavailable"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


# --------------------------------------------------------------------------- #
# Interpretation of one finished process                                      #
# --------------------------------------------------------------------------- #

def classify_mpi(values: dict[str, str], config: Config, verify: bool,
                 tolerance: float, comparison_tolerance: float) -> tuple[str, dict[str, Any]]:
    """Return (outcome, normalised fields) for MPI executable output."""
    missing = [key for key in MPI_REQUIRED_KEYS if key not in values]
    if missing:
        return "parse_error", {"notes": "missing output keys: " + ",".join(missing)}
    fields: dict[str, Any] = {key: values[key] for key in MPI_REQUIRED_KEYS}
    for key in MPI_OPTIONAL_KEYS:
        fields[key] = values.get(key, "")
    fields["elapsed_seconds"] = values["solver_seconds"]
    fields["rank_sum_valid"] = rank_sum_valid(float(values["rank_sum"]), tolerance)
    fields["converged"] = is_true(values["converged"])
    fields["correctness_error"] = values.get("max_abs_difference", "")
    if not verify:
        fields["verification"] = "not_requested"
    elif "max_abs_difference" not in values:
        fields["verification"] = "unsupported"
    else:
        fields["verification"] = (
            "pass" if float(values["max_abs_difference"]) <= comparison_tolerance else "fail"
        )

    if int(values["processes"]) != config.processes:
        return "process_mismatch", fields
    if not fields["converged"]:
        return "non_converged", fields
    if not fields["rank_sum_valid"]:
        return "rank_sum_invalid", fields
    if fields["verification"] == "fail":
        return "numerical_mismatch", fields
    if fields["verification"] == "unsupported":
        return "verification_unsupported", fields
    return "success", fields


def classify_harness(values: dict[str, str], config: Config,
                     tolerance: float) -> tuple[str, dict[str, Any]]:
    """Map the Phase 1 performance_harness output onto the raw-row fields."""
    required = ("nodes", "edges", "actual_threads", "solver_iterations", "solver_error",
                "solver_converged", "rank_sum", "solver_seconds", "graph_load_seconds")
    missing = [key for key in required if key not in values]
    if missing:
        return "parse_error", {"notes": "missing harness keys: " + ",".join(missing)}
    fields: dict[str, Any] = {
        "nodes": values["nodes"],
        "edges": values["edges"],
        "iterations": values["solver_iterations"],
        "error": values["solver_error"],
        "converged": is_true(values["solver_converged"]),
        "rank_sum": values["rank_sum"],
        "rank_sum_valid": rank_sum_valid(float(values["rank_sum"]), tolerance),
        "elapsed_seconds": values["solver_seconds"],
        "load_seconds": values["graph_load_seconds"],
        "peak_rss_kib": values.get("peak_rss_kib", ""),
    }
    if config.implementation == "openmp":
        # The harness always checks OpenMP against the sequential reference.
        fields["correctness_error"] = values.get("max_abs_difference", "")
        fields["verification"] = "pass" if is_true(values.get("numerical_consistency")) else "fail"
    else:
        fields["correctness_error"] = 0.0
        fields["verification"] = "reference"
    if int(values["actual_threads"]) != config.threads:
        return "thread_mismatch", fields
    if not fields["converged"]:
        return "non_converged", fields
    if not fields["rank_sum_valid"]:
        return "rank_sum_invalid", fields
    if fields["verification"] == "fail":
        return "numerical_mismatch", fields
    return "success", fields


# --------------------------------------------------------------------------- #
# Running                                                                      #
# --------------------------------------------------------------------------- #

class Runner:
    def __init__(self, args: argparse.Namespace, run_dir: Path, run_id: str,
                 toolchain: dict[str, str]) -> None:
        self.args = args
        self.run_dir = run_dir
        self.run_id = run_id
        self.toolchain = toolchain
        self.logs = run_dir / "logs"
        self.logs.mkdir(exist_ok=True)
        self.order = 0
        self.host = socket.gethostname()
        self.raw_path = run_dir / "raw_runs.csv"
        self.handle = self.raw_path.open("w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.handle, fieldnames=RAW_FIELDS, extrasaction="ignore")
        self.writer.writeheader()
        self.flush()

    def flush(self) -> None:
        self.handle.flush()
        os.fsync(self.handle.fileno())

    def close(self) -> None:
        self.handle.close()

    def command(self, config: Config, verify: bool) -> tuple[list[str], dict[str, str]]:
        args = self.args
        env = dict(os.environ)
        if config.implementation == "mpi":
            env["OMP_NUM_THREADS"] = "1"  # MPI runs are one thread per rank
            launcher = [args.launcher, "-np", str(config.processes),
                        *shlex.split(args.launcher_args)]
            program = [str(args.mpi_bin), "--graph", str(config.dataset.path),
                       "--damping", repr(args.damping), "--tol", repr(args.tolerance),
                       "--max-iter", str(args.max_iterations)]
            if verify:
                program.append("--verify")
            return launcher + program, env
        env.update({"OMP_DYNAMIC": "FALSE", "OMP_NUM_THREADS": str(config.threads),
                    "OMP_PLACES": "cores", "OMP_PROC_BIND": "close"})
        return [str(args.harness_bin), config.implementation, str(config.dataset.path),
                repr(args.damping), repr(args.tolerance), str(args.max_iterations),
                str(config.threads), repr(args.comparison_tolerance)], env

    def base_row(self, config: Config, phase: str, repetition: int) -> dict[str, Any]:
        args = self.args
        return {
            "experiment": args.experiment,
            "implementation": config.implementation,
            "processes": config.processes,
            "threads": config.threads,
            "dataset_id": config.dataset.dataset_id,
            "dataset_path": relative(config.dataset.path),
            "dataset_bytes": config.dataset.bytes,
            "dataset_sha256": config.dataset.sha256,
            "phase": phase,
            "repetition": repetition,
            "run_id": self.run_id,
            "damping": args.damping,
            "tolerance": args.tolerance,
            "max_iterations": args.max_iterations,
            "comparison_tolerance": args.comparison_tolerance,
            "host": self.host,
            "compiler": self.toolchain.get("mpicxx_version" if config.implementation == "mpi"
                                           else "cxx_version", "unavailable"),
            "mpi_version": self.toolchain.get("mpirun_version", "unavailable")
            if config.implementation == "mpi" else "",
        }

    def record(self, row: dict[str, Any]) -> dict[str, Any]:
        self.writer.writerow(row)
        self.flush()
        return row

    def skip(self, config: Config, phase: str, repetition: int, outcome: str,
             notes: str) -> dict[str, Any]:
        row = self.base_row(config, phase, repetition)
        row.update({"outcome": outcome, "notes": notes, "timestamp_utc": utc_now()})
        return self.record(row)

    def run(self, config: Config, phase: str, repetition: int) -> dict[str, Any]:
        verify = phase == "verify" and config.implementation == "mpi"
        command, env = self.command(config, verify)
        self.order += 1
        row = self.base_row(config, phase, repetition)
        log_path = self.logs / f"{config.key}_{phase}_{repetition}.log"
        row.update({"execution_order": self.order, "timestamp_utc": utc_now(),
                    "command": shlex.join(command), "log_path": relative(log_path)})
        print(f"[{self.order}] {config.key} {phase} #{repetition}: {shlex.join(command)}",
              flush=True)
        start = time.perf_counter()
        try:
            result = subprocess.run(command, env=env, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=self.args.timeout,
                                    check=False)
            wall = time.perf_counter() - start
            stdout, stderr, status = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as expired:
            wall = time.perf_counter() - start
            stdout = expired.stdout or ""
            stderr = expired.stderr or ""
            stdout = stdout.decode() if isinstance(stdout, bytes) else stdout
            stderr = stderr.decode() if isinstance(stderr, bytes) else stderr
            status = "timeout"
        except OSError as error:
            wall, stdout, stderr, status = time.perf_counter() - start, "", str(error), "launch_failed"
        log_path.write_text(f"$ {shlex.join(command)}\n--- stdout\n{stdout}\n--- stderr\n{stderr}\n"
                            f"--- exit_status={status} wall_seconds={wall:.6f}\n", encoding="utf-8")
        row.update({"process_wall_seconds": f"{wall:.9f}", "exit_status": status})

        if status == "timeout":
            row["outcome"] = "timed_out"
        elif status == "launch_failed":
            row["outcome"] = "launch_failed"
            row["notes"] = stderr.strip()[:200]
        elif status != 0:
            row["outcome"] = "abnormal_exit"
            row["notes"] = (stderr.strip().splitlines() or [""])[-1][:200]
        else:
            values = parse_key_values(stdout)
            try:
                if config.implementation == "mpi":
                    outcome, fields = classify_mpi(values, config, verify, self.args.tolerance,
                                                   self.args.comparison_tolerance)
                else:
                    outcome, fields = classify_harness(values, config, self.args.tolerance)
            except ValueError as error:  # non-numeric value in a numeric key
                outcome, fields = "parse_error", {"notes": str(error)}
            row.update(fields)
            row["outcome"] = outcome
        print(f"      -> {row['outcome']} solver={row.get('elapsed_seconds', '')}s "
              f"wall={wall:.3f}s", flush=True)
        return self.record(row)


# --------------------------------------------------------------------------- #
# Planning                                                                     #
# --------------------------------------------------------------------------- #

def load_datasets(args: argparse.Namespace) -> list[Dataset]:
    if args.experiment == "strong":
        path = args.dataset.resolve()
        return [Dataset(dataset_id=path.stem, path=path)]
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    datasets = []
    for entry in manifest["datasets"]:
        processes = int(entry["processes"])
        if processes not in args.processes:
            continue
        path = Path(entry["path"])
        if not path.is_absolute():
            # Generator paths are relative to the directory it was run from;
            # try the repository root, then the manifest's own directory.
            candidates = [ROOT / path, args.manifest.parent / path.name]
            path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])
        datasets.append(Dataset(dataset_id=path.stem, path=path.resolve(), processes=processes,
                                manifest_entry=entry))
    found = {dataset.processes for dataset in datasets}
    missing = [p for p in args.processes if p not in found]
    if missing:
        raise SystemExit(f"weak manifest has no dataset for P={missing}")
    return datasets


def plan_configs(args: argparse.Namespace, datasets: list[Dataset]) -> list[Config]:
    configs: list[Config] = []
    if args.experiment == "strong":
        dataset = datasets[0]
        if args.phase1:
            configs.append(Config("sequential", 1, dataset))
            configs.extend(Config("openmp", threads, dataset) for threads in args.threads)
        configs.extend(Config("mpi", processes, dataset) for processes in args.processes)
    else:
        configs.extend(Config("mpi", dataset.processes or 1, dataset) for dataset in datasets)
    return configs


def memory_estimate(config: Config, factor: float) -> int:
    # Rank 0 loads the full graph and temporarily keeps all local partition
    # payloads while distributing them. Other ranks receive only their local
    # partition, so host-wide memory no longer multiplies by process count.
    return int(config.dataset.bytes * factor)


def detect_toolchain(args: argparse.Namespace) -> dict[str, str]:
    cxx = os.environ.get("CXX", "g++")
    mpicxx = os.environ.get("MPICXX", "mpic++")
    return {
        "cxx_version": command_output([cxx, "--version"]),
        "mpicxx_version": command_output([mpicxx, "--version"]) if shutil.which(mpicxx)
        else "unavailable",
        "mpirun_version": command_output([args.launcher, "--version"])
        if shutil.which(args.launcher) else "unavailable",
    }


def environment(args: argparse.Namespace, run_id: str, toolchain: dict[str, str]) -> dict[str, Any]:
    lscpu = lscpu_values()
    available = available_memory_bytes()
    return {
        "timestamp_utc": utc_now(),
        "run_id": run_id,
        "host": socket.gethostname(),
        "placement": "single host; all MPI ranks share one machine (process scaling, "
                     "not multi-node scaling)",
        "kernel": os.uname().release,
        "wsl_detected": "microsoft" in os.uname().release.lower() or "WSL_INTEROP" in os.environ,
        "cpu_model": cpu_model() or "unavailable",
        "physical_core_count": physical_core_count(lscpu) or "unavailable",
        "logical_processor_count": os.cpu_count() or "unavailable",
        "available_system_memory_bytes": available if available is not None else "unavailable",
        "toolchain": toolchain,
        "compiler_flags": "-std=c++17 -O3 (benchmarks/phase2/scaling/benchmark_mpi.sh)",
        "launcher": args.launcher,
        "launcher_args": args.launcher_args,
        "git": git_metadata(),
        "python": sys.version.split()[0],
        "configuration": {
            "experiment": args.experiment,
            "processes": args.processes,
            "openmp_threads": args.threads if args.experiment == "strong" and args.phase1 else [],
            "repetitions": args.repetitions,
            "warmups": args.warmups,
            "seed": args.seed,
            "damping": args.damping,
            "tolerance": args.tolerance,
            "max_iterations": args.max_iterations,
            "comparison_tolerance": args.comparison_tolerance,
            "verify": not args.no_verify,
            "timing_boundary": "elapsed_seconds = solver iterations only, as reported by the "
                               "executable (MPI_Wtime / steady_clock); process_wall_seconds = "
                               "end-to-end including launch, load and partition",
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("experiment", choices=("strong", "weak"))
    parser.add_argument("--dataset", type=Path, default=ROOT / "data/samples/livejournal_100MB.txt",
                        help="strong: fixed input edge list")
    parser.add_argument("--manifest", type=Path,
                        default=ROOT / "data/samples/weak_scaling/livejournal_weak_2000000epp_manifest.json",
                        help="weak: manifest written by make_weak_scaling_datasets")
    parser.add_argument("--processes", type=parse_int_list, default=list(DEFAULT_PROCESSES))
    parser.add_argument("--threads", type=parse_int_list, default=list(DEFAULT_PROCESSES),
                        help="strong: OpenMP thread counts for the Phase 1 comparison")
    parser.add_argument("--no-phase1", dest="phase1", action="store_false",
                        help="strong: skip the sequential/OpenMP comparison runs")
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    parser.add_argument("--warmups", type=int, default=1,
                        help="unmeasured runs per configuration; for MPI the first one also "
                             "runs --verify against the sequential reference")
    parser.add_argument("--no-verify", action="store_true",
                        help="do not pass --verify to MPI (results are marked unverified)")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--damping", type=float, default=DEFAULT_DAMPING)
    parser.add_argument("--tol", dest="tolerance", type=float, default=DEFAULT_TOLERANCE)
    parser.add_argument("--max-iter", dest="max_iterations", type=int, default=DEFAULT_MAX_ITERATIONS)
    parser.add_argument("--comparison-tolerance", type=float, default=DEFAULT_COMPARISON_TOLERANCE)
    parser.add_argument("--mpi-bin", type=Path, default=ROOT / "build/phase2/mpi_pagerank")
    parser.add_argument("--harness-bin", type=Path, default=ROOT / "build/phase2/performance_harness")
    parser.add_argument("--launcher", default="mpirun")
    parser.add_argument("--launcher-args", default=None,
                        help="extra launcher arguments; default binds ranks to cores on Open MPI")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--memory-factor", type=float, default=DEFAULT_MEMORY_FACTOR)
    parser.add_argument("--allow-low-memory", action="store_true")
    parser.add_argument("--output-root", type=Path, default=ROOT / "results/phase2/scaling")
    parser.add_argument("--plots-root", type=Path, default=ROOT / "plots/phase2/scaling")
    parser.add_argument("--no-analysis", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.repetitions < 1 or args.warmups < 0:
        parser.error("--repetitions must be >= 1 and --warmups >= 0")
    if args.launcher_args is None:
        version = command_output([args.launcher, "--version"]) if shutil.which(args.launcher) else ""
        args.launcher_args = "--bind-to core --map-by core" if "Open MPI" in version else ""

    datasets = load_datasets(args)
    for dataset in datasets:
        if not dataset.path.is_file():
            print(f"error: dataset not found: {dataset.path}", file=sys.stderr)
            return 2
        dataset.bytes = dataset.path.stat().st_size
    configs = plan_configs(args, datasets)

    # Warm-ups (verification first) per configuration in a fixed order, then the
    # measured attempts shuffled with a recorded seed to spread drift (thermal,
    # frequency, background load) across configurations.
    measured = [(config, rep) for config in configs for rep in range(1, args.repetitions + 1)]
    random.Random(args.seed).shuffle(measured)

    if args.dry_run:
        for config in configs:
            print(f"{config.key}: processes={config.processes} threads={config.threads} "
                  f"dataset={relative(config.dataset.path)} "
                  f"memory_estimate_gib={memory_estimate(config, args.memory_factor) / 1024**3:.2f}")
        print(f"launcher args: '{args.launcher_args}'")
        print(f"measured order ({len(measured)}): " +
              " ".join(f"{config.key}#{rep}" for config, rep in measured))
        return 0

    required_bins = [args.harness_bin] if any(c.implementation != "mpi" for c in configs) else []
    if any(c.implementation == "mpi" for c in configs):
        required_bins.append(args.mpi_bin)
        if not shutil.which(args.launcher):
            print(f"error: MPI launcher '{args.launcher}' not found", file=sys.stderr)
            return 3
    for binary in required_bins:
        if not binary.is_file():
            print(f"error: {relative(binary)} not built; run "
                  "benchmarks/phase2/scaling/benchmark_mpi.sh", file=sys.stderr)
            return 3

    for dataset in datasets:
        print(f"hashing {relative(dataset.path)} ...", flush=True)
        dataset.sha256 = sha256_file(dataset.path)

    run_id = unique_run_id()
    run_dir = make_run_directory(args.output_root / args.experiment, run_id)
    toolchain = detect_toolchain(args)
    atomic_write_json(run_dir / "environment.json", environment(args, run_id, toolchain))
    atomic_write_json(run_dir / "datasets.json", [
        {"dataset_id": d.dataset_id, "path": relative(d.path), "bytes": d.bytes,
         "sha256": d.sha256, "processes": d.processes, "weak_manifest_entry": d.manifest_entry}
        for d in datasets])
    if args.experiment == "weak":
        shutil.copy2(args.manifest, run_dir / "weak_manifest.json")

    runner = Runner(args, run_dir, run_id, toolchain)
    status: dict[str, str] = {}
    available = available_memory_bytes()
    try:
        for config in configs:
            needed = memory_estimate(config, args.memory_factor)
            if (available is not None and needed + MEMORY_RESERVE_BYTES > available
                    and not args.allow_low_memory):
                note = (f"estimated {needed / 1024**3:.2f} GiB + 1 GiB reserve exceeds "
                        f"{available / 1024**3:.2f} GiB available; use --allow-low-memory")
                print(f"skip {config.key}: {note}", flush=True)
                status[config.key] = "memory_skipped"
                for rep in range(1, args.repetitions + 1):
                    runner.skip(config, "measured", rep, "memory_skipped", note)
                continue
            status[config.key] = "pending"
            phases = []
            if config.implementation == "mpi" and not args.no_verify:
                phases.append("verify")
            phases += ["warmup"] * max(0, args.warmups - len(phases))
            for index, phase in enumerate(phases, start=1):
                row = runner.run(config, phase, index)
                if phase == "verify" and row["outcome"] != "success":
                    status[config.key] = "verification_failed"
                    break

        for config, rep in measured:
            if status.get(config.key) == "memory_skipped":
                continue
            if status.get(config.key) == "verification_failed":
                runner.skip(config, "measured", rep, "skipped_verification_failed",
                            "verification run did not succeed; see verify log")
                continue
            runner.run(config, "measured", rep)
    except KeyboardInterrupt:
        print("interrupted: raw rows written so far are kept", file=sys.stderr)
        status["interrupted"] = "true"
    finally:
        runner.close()
        atomic_write_json(run_dir / "run_manifest.json", {
            "run_id": run_id, "experiment": args.experiment, "finished_utc": utc_now(),
            "configuration_status": status, "measured_order":
                [f"{config.key}#{rep}" for config, rep in measured],
            "argv": sys.argv})

    print(f"raw results: {relative(runner.raw_path)}")
    if not args.no_analysis:
        from analyze_scaling import analyze_run  # local import keeps matplotlib optional
        analyze_run(run_dir, args.plots_root / args.experiment / run_dir.name)
    return 0 if "interrupted" not in status else 130


if __name__ == "__main__":
    raise SystemExit(main())
