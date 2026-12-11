#!/usr/bin/env python3
"""Summarise and plot a Phase 2 scaling run from its raw_runs.csv only.

Usage:
    python benchmarks/phase2/scaling/analyze_scaling.py results/phase2/scaling/strong/<run_id>
    python benchmarks/phase2/scaling/analyze_scaling.py <run_dir> --plots-dir <dir>

Writes summary.csv and summary.md into the run directory and PNG plots into the
plots directory (default plots/phase2/scaling/<experiment>/<run_id>/).

Statistic: median of successful measured runs (robust to the occasional slow
outlier on a shared laptop); min/max are reported and drawn as error bars.
A configuration contributes to speedup/efficiency only if all its measured
runs succeeded and (for MPI/OpenMP) its correctness verification passed.

Definitions (stated so the report can quote them):
  strong  S(p) = T(1) / T(p) using the same implementation at 1 process/thread
          E(p) = S(p) / p
          S_seq(p) = T_sequential / T(p)  (speedup against the Phase 1 baseline)
          Karp-Flatt e(p) = (1/S - 1/p) / (1 - 1/p), p > 1
  weak    E_w(p) = T(1) / T(p)  (ideal = 1.0, i.e. constant runtime)
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any

SCALING_DIR = Path(__file__).resolve().parent
ROOT = SCALING_DIR.parents[2]

# Reference palette, fixed slot order (validated: CVD dE 26.6, normal dE 35.2).
COLOR = {"mpi": "#257de0", "openmp": "#f47230"}
MARKER = {"mpi": "o", "openmp": "s"}
LABEL = {"mpi": "MPI (processes)", "openmp": "OpenMP (threads)", "sequential": "Sequential"}
REFERENCE_GRAY = "#666666"
TEXT = "#191919"
GRID = "#e6e6e6"

SUMMARY_FIELDS = (
    "experiment", "implementation", "units", "dataset_id", "nodes", "edges",
    "edges_per_process", "successful_runs", "attempted_runs", "complete", "verification",
    "usable", "median_seconds", "min_seconds", "max_seconds", "cv",
    "median_process_wall_seconds", "median_load_seconds", "median_partition_seconds",
    "median_communication_seconds", "median_computation_seconds", "communication_fraction",
    "median_iterations", "max_correctness_error", "speedup_self", "efficiency_self",
    "speedup_vs_sequential", "karp_flatt", "weak_efficiency", "failed_outcomes",
)


def to_float(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


def median_of(rows: list[dict[str, str]], key: str) -> float | None:
    values = [v for v in (to_float(row.get(key)) for row in rows) if v is not None]
    return statistics.median(values) if values else None


def units_of(row: dict[str, str]) -> int:
    return int(row["processes"]) if row["implementation"] == "mpi" else int(row["threads"])


def summarise(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, int, str], list[dict[str, str]]] = {}
    for row in rows:
        groups.setdefault((row["implementation"], units_of(row), row["dataset_id"]), []).append(row)

    summaries: list[dict[str, Any]] = []
    for (implementation, units, dataset_id), group in sorted(
            groups.items(), key=lambda item: (item[0][0] != "sequential", item[0][0], item[0][1])):
        measured = [r for r in group if r["phase"] == "measured"]
        ok = [r for r in measured if r["outcome"] == "success"]
        verify_rows = [r for r in group if r["phase"] == "verify"]
        if implementation == "mpi":
            if verify_rows:
                verification = verify_rows[-1].get("verification") or verify_rows[-1]["outcome"]
            else:
                verification = "not_run"
        elif implementation == "openmp":
            states = {r.get("verification", "") for r in group if r.get("verification")}
            verification = "fail" if "fail" in states else ("pass" if states else "not_run")
        else:
            verification = "reference"
        complete = bool(measured) and len(ok) == len(measured)
        times = [float(r["elapsed_seconds"]) for r in ok]
        mean = statistics.mean(times) if times else None
        first = (ok or group)[0]
        edges = to_float(first.get("edges"))
        comm = median_of(ok, "communication_seconds")
        median_time = statistics.median(times) if times else None
        errors = [v for v in (to_float(r.get("correctness_error")) for r in group) if v is not None]
        summaries.append({
            "experiment": first["experiment"],
            "implementation": implementation,
            "units": units,
            "dataset_id": dataset_id,
            "nodes": first.get("nodes", ""),
            "edges": first.get("edges", ""),
            "edges_per_process": edges / int(first["processes"]) if edges else None,
            "successful_runs": len(ok),
            "attempted_runs": len(measured),
            "complete": complete,
            "verification": verification,
            "usable": complete and verification in ("pass", "reference"),
            "median_seconds": median_time,
            "min_seconds": min(times) if times else None,
            "max_seconds": max(times) if times else None,
            "cv": statistics.stdev(times) / mean if len(times) > 1 and mean else None,
            "median_process_wall_seconds": median_of(ok, "process_wall_seconds"),
            "median_load_seconds": median_of(ok, "load_seconds"),
            "median_partition_seconds": median_of(ok, "partition_seconds"),
            "median_communication_seconds": comm,
            "median_computation_seconds": median_of(ok, "computation_seconds"),
            "communication_fraction": comm / median_time if comm is not None and median_time else None,
            "median_iterations": median_of(ok, "iterations"),
            "max_correctness_error": max(errors) if errors else None,
            "failed_outcomes": sorted({r["outcome"] for r in measured if r["outcome"] != "success"}),
        })
    add_metrics(summaries)
    return summaries


def add_metrics(summaries: list[dict[str, Any]]) -> None:
    def baseline(implementation: str, units: int = 1) -> float | None:
        for s in summaries:
            if s["implementation"] == implementation and s["units"] == units and s["usable"]:
                return s["median_seconds"]
        return None

    sequential = baseline("sequential")
    for s in summaries:
        for key in ("speedup_self", "efficiency_self", "speedup_vs_sequential", "karp_flatt",
                    "weak_efficiency"):
            s[key] = None
        if not s["usable"] or not s["median_seconds"]:
            continue
        p, t = s["units"], s["median_seconds"]
        if s["experiment"] == "weak":
            t1 = baseline(s["implementation"])
            s["weak_efficiency"] = t1 / t if t1 else None
            continue
        if s["implementation"] in ("mpi", "openmp"):
            t1 = baseline(s["implementation"])
            if t1:
                s["speedup_self"] = t1 / t
                s["efficiency_self"] = s["speedup_self"] / p
                if p > 1:
                    s["karp_flatt"] = (1 / s["speedup_self"] - 1 / p) / (1 - 1 / p)
        if sequential:
            s["speedup_vs_sequential"] = sequential / t


def write_summary(run_dir: Path, summaries: list[dict[str, Any]]) -> None:
    with (run_dir / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_FIELDS)
        writer.writeheader()
        for s in summaries:
            writer.writerow({k: ("" if s.get(k) is None else s.get(k)) for k in SUMMARY_FIELDS})

    def fmt(value: Any, digits: int = 3) -> str:
        if value is None or value == "":
            return "–"
        if isinstance(value, float):
            return f"{value:.{digits}g}" if digits >= 4 else f"{value:.{digits}f}"
        return str(value)

    experiment = summaries[0]["experiment"] if summaries else "unknown"
    lines = [f"# Phase 2 {experiment} scaling summary ({run_dir.name})", "",
             "Median solver time over successful measured runs; generated from raw_runs.csv "
             "by analyze_scaling.py. Single host: process scaling, not multi-node scaling.", ""]
    if experiment == "strong":
        lines += ["| Implementation | p | Median s | Min–max s | S(p) self | E(p) self | "
                  "S vs seq | Karp–Flatt | Comm. fraction | Runs ok | Verified |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
        for s in summaries:
            lines.append(
                f"| {LABEL.get(s['implementation'], s['implementation'])} | {s['units']} | "
                f"{fmt(s['median_seconds'], 4)} | {fmt(s['min_seconds'], 4)}–{fmt(s['max_seconds'], 4)} | "
                f"{fmt(s['speedup_self'], 2)} | {fmt(s['efficiency_self'], 2)} | "
                f"{fmt(s['speedup_vs_sequential'], 2)} | {fmt(s['karp_flatt'], 3)} | "
                f"{fmt(s['communication_fraction'], 2)} | "
                f"{s['successful_runs']}/{s['attempted_runs']} | {s['verification']} |")
    else:
        lines += ["| p | Input | Edges | Edges/process | Median s | Min–max s | E_w(p) | "
                  "Comm. fraction | Runs ok | Verified |",
                  "|---:|---|---:|---:|---:|---:|---:|---:|---:|---|"]
        for s in summaries:
            lines.append(
                f"| {s['units']} | {s['dataset_id']} | {s['edges']} | "
                f"{fmt(s['edges_per_process'], 0)} | {fmt(s['median_seconds'], 4)} | "
                f"{fmt(s['min_seconds'], 4)}–{fmt(s['max_seconds'], 4)} | "
                f"{fmt(s['weak_efficiency'], 2)} | {fmt(s['communication_fraction'], 2)} | "
                f"{s['successful_runs']}/{s['attempted_runs']} | {s['verification']} |")
    unusable = [s for s in summaries if not s["usable"]]
    if unusable:
        lines += ["", "Excluded from speedup/efficiency (incomplete or unverified):"]
        lines += [f"- {s['implementation']} p={s['units']}: verification={s['verification']}, "
                  f"failed={s['failed_outcomes']}, ok {s['successful_runs']}/{s['attempted_runs']}"
                  for s in unusable]
    (run_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------- #
# Plots                                                                        #
# --------------------------------------------------------------------------- #

def style_axes(ax: Any, xs: list[int], xlabel: str, ylabel: str, title: str) -> None:
    ax.set_xscale("log", base=2)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(x) for x in xs])
    ax.minorticks_off()
    ax.set_xlabel(xlabel, color=TEXT)
    ax.set_ylabel(ylabel, color=TEXT)
    ax.set_title(title, color=TEXT, loc="left", fontsize=11)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color("#bbbbbb")
    ax.tick_params(colors="#666666")


def series(summaries: list[dict[str, Any]], implementation: str, key: str) -> tuple[list, list]:
    points = [(s["units"], s[key]) for s in summaries
              if s["implementation"] == implementation and s["usable"] and s[key] is not None]
    return [p for p, _ in points], [v for _, v in points]


def plot_line(ax: Any, summaries: list[dict[str, Any]], implementation: str, key: str,
              error_bars: bool = False) -> None:
    xs, ys = series(summaries, implementation, key)
    if not xs:
        return
    kwargs = dict(color=COLOR[implementation], marker=MARKER[implementation], markersize=7,
                  linewidth=2, label=LABEL[implementation], markeredgecolor="white",
                  markeredgewidth=1.5)
    if error_bars:
        rows = [s for s in summaries if s["implementation"] == implementation and s["usable"]]
        low = [s["median_seconds"] - s["min_seconds"] for s in rows]
        high = [s["max_seconds"] - s["median_seconds"] for s in rows]
        ax.errorbar(xs, ys, yerr=[low, high], capsize=3, elinewidth=1, **kwargs)
    else:
        ax.plot(xs, ys, **kwargs)


def write_plots(summaries: list[dict[str, Any]], plots_dir: Path, run_name: str) -> list[Path]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipped plots (pip install -r benchmarks/requirements.txt)",
              file=sys.stderr)
        return []
    usable = [s for s in summaries if s["usable"] and s["median_seconds"]]
    if not usable:
        print("no usable configurations; no plots written", file=sys.stderr)
        return []
    plots_dir.mkdir(parents=True, exist_ok=True)
    experiment = summaries[0]["experiment"]
    xs = sorted({s["units"] for s in summaries if s["implementation"] != "sequential"})
    written: list[Path] = []
    footer = f"run {run_name} · median of measured runs · single host (not multi-node)"

    def save(fig: Any, name: str) -> None:
        fig.text(0.01, 0.01, footer, fontsize=7, color="#666666")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        path = plots_dir / name
        fig.savefig(path, dpi=150)
        plt.close(fig)
        written.append(path)

    implementations = [i for i in ("mpi", "openmp") if any(s["implementation"] == i for s in usable)]
    if experiment == "strong":
        dataset = usable[0]["dataset_id"]
        sequential = next((s for s in usable if s["implementation"] == "sequential"), None)

        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        for implementation in implementations:
            plot_line(ax, summaries, implementation, "median_seconds", error_bars=True)
        if sequential:
            ax.axhline(sequential["median_seconds"], color=REFERENCE_GRAY, linestyle="--",
                       linewidth=1.2, label=f"Sequential ({sequential['median_seconds']:.3g} s)")
        style_axes(ax, xs, "processes / threads", "solver time (s)",
                   f"Strong scaling runtime — {dataset}")
        ax.set_ylim(bottom=0)
        ax.legend(frameon=False)
        save(fig, "strong_runtime.png")

        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        ax.plot(xs, xs, color=REFERENCE_GRAY, linestyle=":", linewidth=1.2, label="Ideal S(p) = p")
        for implementation in implementations:
            plot_line(ax, summaries, implementation, "speedup_self")
        style_axes(ax, xs, "processes / threads", "speedup S(p) = T(1) / T(p)",
                   f"Strong scaling speedup (self-relative) — {dataset}")
        ax.set_ylim(bottom=0)
        ax.legend(frameon=False)
        save(fig, "strong_speedup.png")

        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        ax.axhline(1.0, color=REFERENCE_GRAY, linestyle=":", linewidth=1.2, label="Ideal E = 1")
        for implementation in implementations:
            plot_line(ax, summaries, implementation, "efficiency_self")
        style_axes(ax, xs, "processes / threads", "parallel efficiency E(p) = S(p) / p",
                   f"Strong scaling efficiency — {dataset}")
        ax.set_ylim(0, 1.15)
        ax.legend(frameon=False)
        save(fig, "strong_efficiency.png")

        if sequential:
            fig, ax = plt.subplots(figsize=(6.4, 4.2))
            ax.axhline(1.0, color=REFERENCE_GRAY, linestyle="--", linewidth=1.2,
                       label="Sequential baseline")
            for implementation in implementations:
                plot_line(ax, summaries, implementation, "speedup_vs_sequential")
            style_axes(ax, xs, "processes / threads", "speedup vs sequential",
                       f"MPI vs OpenMP vs Sequential — {dataset}")
            ax.set_ylim(bottom=0)
            ax.legend(frameon=False)
            save(fig, "comparison_vs_sequential.png")
    else:
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        plot_line(ax, summaries, "mpi", "median_seconds", error_bars=True)
        t1 = next((s["median_seconds"] for s in usable if s["units"] == 1), None)
        if t1:
            ax.axhline(t1, color=REFERENCE_GRAY, linestyle=":", linewidth=1.2,
                       label="Ideal (constant time)")
        epp = usable[0]["edges_per_process"]
        style_axes(ax, xs, "processes (input grows with p)", "solver time (s)",
                   f"Weak scaling runtime — ~{epp / 1e6:.1f}M edges per process" if epp
                   else "Weak scaling runtime")
        ax.set_ylim(bottom=0)
        ax.legend(frameon=False)
        save(fig, "weak_runtime.png")

        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        ax.axhline(1.0, color=REFERENCE_GRAY, linestyle=":", linewidth=1.2, label="Ideal E_w = 1")
        plot_line(ax, summaries, "mpi", "weak_efficiency")
        style_axes(ax, xs, "processes (input grows with p)", "weak efficiency T(1) / T(p)",
                   "Weak scaling efficiency")
        ax.set_ylim(0, 1.15)
        ax.legend(frameon=False)
        save(fig, "weak_efficiency.png")

    # Communication vs computation breakdown, only if the executable reported both.
    breakdown = [s for s in usable if s["implementation"] == "mpi"
                 and s["median_communication_seconds"] is not None
                 and s["median_computation_seconds"] is not None]
    if breakdown:
        fig, ax = plt.subplots(figsize=(6.4, 4.2))
        labels = [str(s["units"]) for s in breakdown]
        comp = [s["median_computation_seconds"] for s in breakdown]
        comm = [s["median_communication_seconds"] for s in breakdown]
        ax.bar(labels, comp, width=0.55, color=COLOR["mpi"], label="computation",
               edgecolor="white", linewidth=2)
        ax.bar(labels, comm, width=0.55, bottom=comp, color=COLOR["openmp"],
               label="communication", edgecolor="white", linewidth=2)
        ax.set_xlabel("MPI processes", color=TEXT)
        ax.set_ylabel("median time (s), max over ranks", color=TEXT)
        ax.set_title(f"MPI time breakdown ({experiment})", color=TEXT, loc="left", fontsize=11)
        ax.grid(True, axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(frameon=False)
        save(fig, f"{experiment}_mpi_breakdown.png")
    return written


def analyze_run(run_dir: Path, plots_dir: Path | None = None) -> list[dict[str, Any]]:
    run_dir = run_dir.resolve()
    with (run_dir / "raw_runs.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        print(f"{run_dir}/raw_runs.csv has no rows", file=sys.stderr)
        return []
    summaries = summarise(rows)
    write_summary(run_dir, summaries)
    experiment = rows[0]["experiment"]
    plots_dir = plots_dir or ROOT / "plots/phase2/scaling" / experiment / run_dir.name
    written = write_plots(summaries, plots_dir, run_dir.name)
    (run_dir / "metrics.json").write_text(json.dumps(
        {"summaries": summaries, "plots": [str(p) for p in written]}, indent=2, default=str) + "\n",
        encoding="utf-8")
    print(f"summary: {run_dir / 'summary.md'}")
    for path in written:
        print(f"plot: {path}")
    return summaries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--plots-dir", type=Path, default=None)
    args = parser.parse_args(argv)
    if not (args.run_dir / "raw_runs.csv").is_file():
        parser.error(f"{args.run_dir} has no raw_runs.csv")
    analyze_run(args.run_dir, args.plots_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
