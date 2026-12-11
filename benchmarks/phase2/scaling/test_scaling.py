#!/usr/bin/env python3
"""Tests for the Phase 2 scaling tooling.

Run from the repository root:
    python3 -m unittest discover -s benchmarks/phase2/scaling -p "test_*.py" -v

The end-to-end tests use a FAKE mpirun and a FAKE MPI binary written to a temp
directory. They validate orchestration, parsing, correctness gating and
analysis only; their numbers are not measurements and are never written into
results/ or plots/.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCALING_DIR = Path(__file__).resolve().parent
ROOT = SCALING_DIR.parents[2]
sys.path.insert(0, str(SCALING_DIR))

import analyze_scaling  # noqa: E402
import scaling_runner  # noqa: E402

TINY_GRAPH = ROOT / "tests/data/tiny_graph.txt"

FAKE_MPIRUN = """#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
np = args[args.index("-np") + 1]
program = [a for a in args if not a.startswith("-") and a != np][0]
rest = args[args.index(program) + 1:]
os.environ["FAKE_NP"] = np
os.execv(program, [program, *rest])
"""

# Fake MPI PageRank: prints the agreed key=value contract. FAKE_MODE selects a
# failure mode so the runner's classification can be tested.
FAKE_MPI = """#!/usr/bin/env python3
import os, sys
np = int(os.environ["FAKE_NP"])
mode = os.environ.get("FAKE_MODE", "ok")
verify = "--verify" in sys.argv
if mode == "crash":
    sys.stderr.write("rank 0: segfault\\n"); sys.exit(139)
solver = 1.0 / np + 0.05 * (np - 1)
print(f"processes={np}")
print("nodes=6"); print("edges=8"); print("iterations=20")
print("error=5e-7"); print("converged=true")
print("rank_sum=1.0000000001")
print(f"solver_seconds={solver}")
print(f"communication_seconds={0.05 * (np - 1)}")
print(f"computation_seconds={1.0 / np}")
print("load_seconds=0.01")
if verify and mode != "noverify":
    print("max_abs_difference=" + ("1e-3" if mode == "wrong" else "1e-15"))
"""


def write_executable(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class ClassifyTests(unittest.TestCase):
    def config(self, processes: int = 2) -> scaling_runner.Config:
        dataset = scaling_runner.Dataset("tiny", TINY_GRAPH)
        return scaling_runner.Config("mpi", processes, dataset)

    def values(self, **overrides: str) -> dict[str, str]:
        base = {"processes": "2", "nodes": "6", "edges": "8", "iterations": "20",
                "error": "5e-7", "converged": "true", "rank_sum": "1.0",
                "solver_seconds": "0.5"}
        base.update(overrides)
        return base

    def classify(self, values: dict[str, str], verify: bool = False) -> str:
        outcome, _ = scaling_runner.classify_mpi(values, self.config(), verify, 1e-6, 1e-6)
        return outcome

    def test_success(self) -> None:
        self.assertEqual(self.classify(self.values()), "success")

    def test_missing_key_is_parse_error(self) -> None:
        values = self.values()
        del values["solver_seconds"]
        self.assertEqual(self.classify(values), "parse_error")

    def test_process_mismatch(self) -> None:
        self.assertEqual(self.classify(self.values(processes="1")), "process_mismatch")

    def test_non_converged(self) -> None:
        self.assertEqual(self.classify(self.values(converged="false")), "non_converged")

    def test_rank_sum_invalid(self) -> None:
        self.assertEqual(self.classify(self.values(rank_sum="0.98")), "rank_sum_invalid")

    def test_verification_pass_fail_unsupported(self) -> None:
        self.assertEqual(self.classify(self.values(max_abs_difference="1e-12"), True), "success")
        self.assertEqual(self.classify(self.values(max_abs_difference="1e-4"), True),
                         "numerical_mismatch")
        self.assertEqual(self.classify(self.values(), True), "verification_unsupported")

    def test_rank_sum_rule_matches_phase1_harness(self) -> None:
        self.assertTrue(scaling_runner.rank_sum_valid(1.0 + 9e-6, 1e-6))
        self.assertFalse(scaling_runner.rank_sum_valid(1.0 + 2e-5, 1e-6))


class MetricTests(unittest.TestCase):
    def row(self, implementation: str, units: int, seconds: float, phase: str = "measured",
            outcome: str = "success", verification: str = "not_requested",
            experiment: str = "strong") -> dict[str, str]:
        return {"experiment": experiment, "implementation": implementation,
                "processes": str(units if implementation == "mpi" else 1),
                "threads": str(units if implementation == "openmp" else 1),
                "dataset_id": "d", "nodes": "10", "edges": str(100 * units), "phase": phase,
                "outcome": outcome, "elapsed_seconds": str(seconds),
                "verification": verification, "correctness_error": ""}

    def test_strong_metrics(self) -> None:
        rows = [self.row("sequential", 1, 8.0, verification="reference")]
        for p, t in ((1, 10.0), (2, 5.0), (4, 4.0)):
            rows.append(self.row("mpi", p, t, phase="verify", verification="pass"))
            rows += [self.row("mpi", p, t), self.row("mpi", p, t * 1.2), self.row("mpi", p, t * 0.9)]
        summaries = {(s["implementation"], s["units"]): s for s in analyze_scaling.summarise(rows)}
        self.assertAlmostEqual(summaries[("mpi", 2)]["speedup_self"], 2.0)
        self.assertAlmostEqual(summaries[("mpi", 4)]["efficiency_self"], 0.625)
        self.assertAlmostEqual(summaries[("mpi", 4)]["speedup_vs_sequential"], 2.0)
        # Karp-Flatt for S=2.5, p=4: (0.4 - 0.25) / 0.75 = 0.2
        self.assertAlmostEqual(summaries[("mpi", 4)]["karp_flatt"], 0.2)

    def test_unverified_or_failed_configs_are_excluded(self) -> None:
        rows = [self.row("mpi", 1, 10.0, phase="verify", verification="pass"),
                self.row("mpi", 1, 10.0),
                self.row("mpi", 2, 5.0, phase="verify", verification="fail",
                         outcome="numerical_mismatch"),
                self.row("mpi", 2, 5.0),
                self.row("mpi", 4, 3.0, phase="verify", verification="pass"),
                self.row("mpi", 4, 3.0), self.row("mpi", 4, 0.0, outcome="timed_out")]
        summaries = {s["units"]: s for s in analyze_scaling.summarise(rows)}
        self.assertTrue(summaries[1]["usable"])
        self.assertFalse(summaries[2]["usable"])
        self.assertIsNone(summaries[2]["speedup_self"])
        self.assertFalse(summaries[4]["complete"])
        self.assertIsNone(summaries[4]["speedup_self"])

    def test_weak_efficiency(self) -> None:
        rows = []
        for p, t in ((1, 2.0), (2, 2.5), (4, 4.0)):
            rows.append(self.row("mpi", p, t, phase="verify", verification="pass",
                                 experiment="weak"))
            rows.append(self.row("mpi", p, t, experiment="weak"))
        summaries = {s["units"]: s for s in analyze_scaling.summarise(rows)}
        self.assertAlmostEqual(summaries[2]["weak_efficiency"], 0.8)
        self.assertAlmostEqual(summaries[4]["weak_efficiency"], 0.5)
        self.assertAlmostEqual(summaries[4]["edges_per_process"], 100.0)


class WeakGeneratorTests(unittest.TestCase):
    def test_tiny_graph_bounds_and_cut_edges(self) -> None:
        compiler = shutil.which(os.environ.get("CXX", "g++"))
        if not compiler:
            self.skipTest("no C++ compiler")
        with tempfile.TemporaryDirectory() as temp:
            binary = Path(temp) / "gen"
            subprocess.run([compiler, "-std=c++17", "-O2",
                            str(SCALING_DIR / "make_weak_scaling_datasets.cpp"), "-o",
                            str(binary)], check=True)
            subprocess.run([str(binary), "--input", str(TINY_GRAPH), "--output-dir", temp,
                            "--processes", "1,2,4", "--edges-per-process", "2"],
                           check=True, stdout=subprocess.DEVNULL)
            manifest = json.loads((Path(temp) / "weak_manifest.json").read_text())
            by_p = {d["processes"]: d for d in manifest["datasets"]}
            # Vertices 0..2 induce 0->1, 0->2, 1->2, 2->0; 2->3 and 3->2 are cut.
            self.assertEqual(by_p[1]["vertex_bound"], 3)
            self.assertEqual(by_p[1]["edges"], 4)
            self.assertEqual(by_p[1]["cut_edges_filtered"], 2)
            self.assertEqual(by_p[4]["edges"], 8)
            p4 = (Path(temp) / "weak_p4.txt").read_text().split("\n")
            self.assertIn("4 4", p4)  # self-loop preserved
            p1 = (Path(temp) / "weak_p1.txt").read_text().split()
            self.assertEqual(p1, ["0", "1", "0", "2", "1", "2", "2", "0"])  # order kept


class EndToEndTests(unittest.TestCase):
    """Runner + analysis against a fake MPI and the real Phase 1 harness."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        base = Path(cls.temp.name)
        cls.mpirun = write_executable(base / "mpirun", FAKE_MPIRUN)
        cls.mpi_bin = write_executable(base / "fake_mpi_pagerank", FAKE_MPI)
        cls.harness = base / "performance_harness"
        compiler = shutil.which(os.environ.get("CXX", "g++"))
        cls.have_harness = False
        if compiler:
            result = subprocess.run(
                [compiler, "-std=c++17", "-O2", "-fopenmp",
                 str(ROOT / "src/sequential/graph.cpp"), str(ROOT / "src/sequential/pagerank.cpp"),
                 str(ROOT / "src/openmp/pagerank_omp.cpp"),
                 str(ROOT / "benchmarks/performance_harness.cpp"),
                 "-I", str(ROOT / "src/sequential"), "-o", str(cls.harness)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            cls.have_harness = result.returncode == 0

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_runner(self, *extra: str, mode: str = "ok") -> Path:
        output = Path(self.temp.name) / f"results_{mode}_{len(extra)}"
        os.environ["FAKE_MODE"] = mode
        try:
            code = scaling_runner.main([
                "strong", "--dataset", str(TINY_GRAPH), "--repetitions", "2",
                "--launcher", str(self.mpirun), "--launcher-args", "",
                "--mpi-bin", str(self.mpi_bin), "--harness-bin", str(self.harness),
                "--output-root", str(output),
                "--plots-root", str(Path(self.temp.name) / f"plots_{mode}"), *extra])
        finally:
            os.environ.pop("FAKE_MODE", None)
        self.assertEqual(code, 0)
        runs = list((output / "strong").iterdir())
        self.assertEqual(len(runs), 1)
        return runs[0]

    def read_rows(self, run_dir: Path) -> list[dict[str, str]]:
        with (run_dir / "raw_runs.csv").open(newline="") as handle:
            return list(csv.DictReader(handle))

    def test_strong_with_phase1_comparison(self) -> None:
        if not self.have_harness:
            self.skipTest("could not build the Phase 1 harness (needs g++ with OpenMP)")
        run_dir = self.run_runner("--threads", "1,2")
        rows = self.read_rows(run_dir)
        measured = [r for r in rows if r["phase"] == "measured"]
        # sequential + openmp(1,2) + mpi(1,2,4,8) = 7 configs x 2 repetitions
        self.assertEqual(len(measured), 14)
        self.assertTrue(all(r["outcome"] == "success" for r in rows), {r["outcome"] for r in rows})
        verify = [r for r in rows if r["phase"] == "verify"]
        self.assertEqual(len(verify), 4)
        self.assertIn("--verify", verify[0]["command"])
        self.assertNotIn("--verify", measured[0]["command"])
        for name in ("environment.json", "datasets.json", "run_manifest.json", "summary.csv",
                     "summary.md", "metrics.json"):
            self.assertTrue((run_dir / name).is_file(), name)
        with (run_dir / "summary.csv").open(newline="") as handle:
            summaries = {(s["implementation"], int(s["units"])): s
                         for s in csv.DictReader(handle)}
        self.assertAlmostEqual(float(summaries[("mpi", 2)]["speedup_self"]), 1.0 / 0.55, places=2)
        self.assertNotEqual(summaries[("openmp", 2)]["speedup_vs_sequential"], "")
        plots = Path(self.temp.name) / "plots_ok" / "strong" / run_dir.name
        for name in ("strong_runtime.png", "strong_speedup.png", "strong_efficiency.png",
                     "comparison_vs_sequential.png", "strong_mpi_breakdown.png"):
            self.assertTrue((plots / name).is_file(), name)

    def test_wrong_results_block_measured_runs(self) -> None:
        run_dir = self.run_runner("--no-phase1", "--processes", "1,2", mode="wrong")
        rows = self.read_rows(run_dir)
        self.assertEqual({r["outcome"] for r in rows if r["phase"] == "verify"},
                         {"numerical_mismatch"})
        self.assertEqual({r["outcome"] for r in rows if r["phase"] == "measured"},
                         {"skipped_verification_failed"})
        status = json.loads((run_dir / "run_manifest.json").read_text())["configuration_status"]
        self.assertEqual(set(status.values()), {"verification_failed"})

    def test_crash_is_recorded(self) -> None:
        run_dir = self.run_runner("--no-phase1", "--processes", "2", "--no-verify",
                                  "--warmups", "0", mode="crash")
        rows = self.read_rows(run_dir)
        self.assertEqual({r["outcome"] for r in rows}, {"abnormal_exit"})
        self.assertEqual({r["exit_status"] for r in rows}, {"139"})
        log = (ROOT / rows[0]["log_path"]) if not Path(rows[0]["log_path"]).is_absolute() \
            else Path(rows[0]["log_path"])
        self.assertIn("segfault", log.read_text())


if __name__ == "__main__":
    unittest.main()
