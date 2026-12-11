#!/usr/bin/env python3

import csv
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "phase2" / "communication"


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
    rows = read_csv(RESULTS / "ping_pong.csv")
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

    print(f"Ping-pong summary: {output}")


def analyze_overlap(input_name, summary_name, plot_name=None):
    path = RESULTS / input_name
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


def main():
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

    print("\nAnalysis complete. Generated files:")
    for path in sorted(RESULTS.glob("*summary.csv")):
        print(f"  {path.name}")
    for name in (
        "ping_pong_latency.png",
        "ping_pong_bandwidth.png",
        "overlap_comparison.png",
    ):
        path = RESULTS / name
        if path.exists():
            print(f"  {path.name}")


if __name__ == "__main__":
    main()
