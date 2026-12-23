#!/usr/bin/env python3

import csv
import argparse
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
SOURCE_RESULTS = ROOT / "results" / "phase2" / "communication"
RESULTS = SOURCE_RESULTS


def read_csv(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def median(values):
    return statistics.median(values) if values else 0.0


def percentile(values, percentage):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = int((percentage / 100) * (len(ordered) - 1))
    return ordered[index]


def analyze_ping_pong():
    rows = read_csv(SOURCE_RESULTS / "ping_pong.csv")
    grouped = defaultdict(lambda: defaultdict(list))

    for row in rows:
        size = int(row["message_bytes"])
        for field in (
            "round_trip_seconds",
            "estimated_one_way_latency_seconds",
            "effective_bandwidth_bytes_per_second",
        ):
            grouped[size][field].append(float(row[field]))

    output = RESULTS / "ping_pong_summary.csv"
    sizes = sorted(grouped)
    latencies = []
    bandwidths = []

    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "message_bytes",
            "median_round_trip_seconds",
            "median_one_way_latency_seconds",
            "median_effective_bandwidth_bytes_per_second",
            "samples",
        ])

        for size in sizes:
            values = grouped[size]
            latency = median(values["estimated_one_way_latency_seconds"])
            bandwidth = median(values["effective_bandwidth_bytes_per_second"])

            latencies.append(latency * 1e6)
            bandwidths.append(bandwidth / 1e9)

            writer.writerow([
                size,
                median(values["round_trip_seconds"]),
                latency,
                bandwidth,
                len(values["round_trip_seconds"]),
            ])

    labels = [str(size) for size in sizes]

    plt.figure()
    plt.plot(labels, latencies, marker="o")
    plt.xlabel("Message size (bytes)")
    plt.ylabel("Estimated one-way latency (microseconds)")
    plt.title("MPI Ping-Pong Latency")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(RESULTS / "ping_pong_latency.png", dpi=200)
    plt.close()

    plt.figure()
    plt.plot(labels, bandwidths, marker="o")
    plt.xlabel("Message size (bytes)")
    plt.ylabel("Effective bandwidth (GB/s)")
    plt.title("MPI Ping-Pong Effective Bandwidth")
    plt.grid(True)
    plt.tight_layout()
    plt.savefig(RESULTS / "ping_pong_bandwidth.png", dpi=200)
    plt.close()

    # One report-ready view that separates the small-message latency region
    # from the larger-message bandwidth region. Zero-byte measurements remain
    # in the CSV/table but are omitted on the logarithmic x-axis.
    nonzero = [i for i, size in enumerate(sizes) if size > 0]
    x_sizes = [sizes[i] for i in nonzero]
    rtt_us = [median(grouped[sizes[i]]["round_trip_seconds"]) * 1e6 for i in nonzero]
    bw_gbs = [median(grouped[sizes[i]]["effective_bandwidth_bytes_per_second"]) / 1e9
              for i in nonzero]
    figure, left = plt.subplots(figsize=(8.4, 4.8))
    left.axvspan(1, 1024, color="#dceaf7", alpha=0.75, label="Latency-sensitive (≤1 KiB)")
    left.axvspan(16384, max(x_sizes), color="#e4f2df", alpha=0.65,
                 label="Bandwidth-sensitive (≥16 KiB)")
    left.plot(x_sizes, rtt_us, marker="o", color="#1f4e79", label="Round-trip time")
    left.set_xscale("log", base=2)
    left.set_xlabel("Message size (bytes; log₂ scale)")
    left.set_ylabel("Median round-trip time (µs)")
    left.grid(True, which="both", alpha=0.25)
    right = left.twinx()
    right.plot(x_sizes, bw_gbs, marker="s", linestyle="--", color="#b04a3a",
               label="Effective bandwidth")
    right.set_ylabel("Effective bandwidth (GB/s)")
    lines, labels = left.get_legend_handles_labels()
    lines2, labels2 = right.get_legend_handles_labels()
    left.legend(lines + lines2, labels + labels2, loc="upper left", fontsize=8)
    left.set_title("MPI ping-pong: latency and bandwidth regions")
    figure.tight_layout()
    figure.savefig(RESULTS / "ping_pong_regions.png", dpi=200)
    plt.close(figure)

    print(f"Ping-pong summary: {output}")


def analyze_overlap(input_name, summary_name, plot_name=None):
    path = SOURCE_RESULTS / input_name
    if not path.exists():
        print(f"Skipping missing file: {path}")
        return

    rows = read_csv(path)
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))

    fields = (
        "total_seconds",
        "independent_computation_seconds",
        "communication_only_seconds",
        "wait_seconds",
        "post_to_completion_seconds",
    )

    for row in rows:
        size = int(row["message_bytes"])
        mode = row["mode"]

        for field in fields:
            if row[field]:
                grouped[size][mode][field].append(float(row[field]))

    output = RESULTS / summary_name

    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([
            "message_bytes",
            "mode",
            "samples",
            "median_total_seconds",
            "p90_total_seconds",
            "median_independent_computation_seconds",
            "median_communication_only_seconds",
            "median_wait_seconds",
            "median_post_to_completion_seconds",
        ])

        for size in sorted(grouped):
            for mode in ("blocking", "nonblocking"):
                values = grouped[size][mode]
                totals = values["total_seconds"]

                if not totals:
                    continue

                writer.writerow([
                    size,
                    mode,
                    len(totals),
                    median(totals),
                    percentile(totals, 90),
                    median(values["independent_computation_seconds"]),
                    median(values["communication_only_seconds"])
                    if values["communication_only_seconds"]
                    else "",
                    median(values["wait_seconds"])
                    if values["wait_seconds"]
                    else "",
                    median(values["post_to_completion_seconds"])
                    if values["post_to_completion_seconds"]
                    else "",
                ])

    if plot_name:
        sizes = sorted(grouped)
        blocking = []
        nonblocking = []

        for size in sizes:
            blocking.append(
                median(grouped[size]["blocking"]["total_seconds"]) * 1000
            )
            nonblocking.append(
                median(grouped[size]["nonblocking"]["total_seconds"]) * 1000
            )

        labels = [str(size) for size in sizes]

        plt.figure()
        plt.plot(labels, blocking, marker="o", label="Blocking")
        plt.plot(labels, nonblocking, marker="o", label="Nonblocking")
        plt.xlabel("Message size (bytes)")
        plt.ylabel("Median total execution time (ms)")
        plt.title("Blocking vs. Nonblocking MPI Communication")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.savefig(RESULTS / plot_name, dpi=200)
        plt.close()

    print(f"Overlap summary: {output}")


def analyze_hidden_communication():
    rows = read_csv(SOURCE_RESULTS / "overlap_repeat.csv")
    grouped = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for row in rows:
        if row["communication_only_seconds"]:
            grouped[int(row["message_bytes"])][row["mode"]]["blocking_communication"].append(
                float(row["communication_only_seconds"]))
        if row["wait_seconds"]:
            grouped[int(row["message_bytes"])][row["mode"]]["nonblocking_wait"].append(
                float(row["wait_seconds"]))
    output = RESULTS / "overlap_hidden_estimate.csv"
    with output.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["message_bytes", "blocking_communication_median_s", "nonblocking_wait_median_s",
                         "estimated_hidden_s", "estimated_hidden_fraction", "interpretation"])
        for size in sorted(grouped):
            blocking = grouped[size]["blocking"]["blocking_communication"]
            wait = grouped[size]["nonblocking"]["nonblocking_wait"]
            if not blocking or not wait:
                continue
            base = median(blocking)
            residual = median(wait)
            hidden = max(0.0, base - residual)
            writer.writerow([size, base, residual, hidden, hidden / base if base else "",
                             "estimate: blocking Sendrecv communication median minus nonblocking residual wait"])
    print(f"Overlap estimate: {output}")


def main():
    global RESULTS
    parser = argparse.ArgumentParser(description="Analyze preserved MPI communication CSV evidence.")
    parser.add_argument("--output-dir", type=Path,
                        help="new output directory; defaults to the historical communication directory")
    args = parser.parse_args()
    if args.output_dir:
        RESULTS = args.output_dir.resolve()
    RESULTS.mkdir(parents=True, exist_ok=True)

    analyze_ping_pong()

    analyze_overlap(
        "overlap.csv",
        "overlap_summary.csv",
        "overlap_comparison.png",
    )

    analyze_overlap(
        "overlap_repeat.csv",
        "overlap_repeat_summary.csv",
    )
    analyze_hidden_communication()

    print("\nAnalysis complete. Generated files:")
    for path in sorted(RESULTS.glob("*summary.csv")):
        print(f"  {path.name}")
    if (RESULTS / "overlap_hidden_estimate.csv").exists():
        print("  overlap_hidden_estimate.csv")
    for name in (
        "ping_pong_latency.png",
        "ping_pong_bandwidth.png",
        "ping_pong_regions.png",
        "overlap_comparison.png",
    ):
        path = RESULTS / name
        if path.exists():
            print(f"  {path.name}")


if __name__ == "__main__":
    main()
