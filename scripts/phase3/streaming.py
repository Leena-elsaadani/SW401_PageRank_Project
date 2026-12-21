"""Run one or more Streaming jobs, auditing each complete state on the driver."""
import argparse
from array import array
import csv
import hashlib
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import time

TASKS = Path("build/phase3").resolve()
COUNTERS = ["Map output records", "Combine input records", "Combine output records",
            "Reduce input records", "Reduce shuffle bytes", "Spilled Records",
            "Failed map tasks", "Failed reduce tasks"]


def inspect_state(paths):
    ranks = array("d")
    structures = array("Q")
    dangling = 0.0
    for path in paths:
        with path.open("rb") as stream:
            for line in stream:
                key, value, edges = line.rstrip(b"\n").split(b"\t", 2)
                i, rank = int(key), float(value)
                if not 0 <= i < 2**31 or not math.isfinite(rank) or rank < 0:
                    raise ValueError("invalid vertex or rank")
                if i >= len(ranks):
                    gap = i + 1 - len(ranks)
                    ranks.extend(array("d", [-1]) * gap)
                    structures.extend(array("Q", [0]) * gap)
                if ranks[i] != -1:
                    raise ValueError(f"duplicate vertex {i}")
                ranks[i] = rank
                structures[i] = int.from_bytes(hashlib.blake2b(edges, digest_size=8).digest(), "big")
                if edges == b"0\t":
                    dangling += rank
    if -1 in ranks or abs(math.fsum(ranks) - 1) > 1e-8:
        raise ValueError("missing vertex or invalid rank sum")
    return ranks, structures, dangling


def job(args, source, destination, mode, n, mass, log):
    if args.local:
        command = ["java", "-cp", str(Path("build/hadoop-lib/*").absolute()),
                   "org.apache.hadoop.streaming.HadoopStreaming",
                   "-D", "mapreduce.framework.name=local", "-D", "fs.defaultFS=file:///"]
    else:
        command = ["hadoop", "jar", os.environ["STREAMING_JAR"]]
    tasks = ["mapper", "reducer"] + (["combiner"] if mode == "on" else [])
    command += ["-D", f"mapreduce.job.name=PageRank-{mode}",
                "-D", f"mapreduce.job.reduces={args.reducers}",
                "-D", "mapreduce.output.fileoutputformat.compress=false",
                "-files", ",".join(str(TASKS / name) for name in tasks),
                "-mapper", "mapper", "-reducer", f"reducer {n} {mass:.17g}",
                "-input", source, "-output", destination]
    if mode == "on":
        command += ["-combiner", "combiner"]
    # LocalJobRunner creates executable symlinks in the working directory.
    with tempfile.TemporaryDirectory(dir=TASKS) as sandbox, log.open("w") as stream:
        print(shlex.join(command), file=stream, flush=True)
        start = time.monotonic()
        subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True,
                       cwd=sandbox if args.local else None)
        duration = time.monotonic() - start
    summary = log.read_text().rsplit("Counters:", 1)[-1]
    counters = dict(re.findall(r"^\s*([A-Za-z ]+?)\s*=\s*(\d+)\s*$", summary, re.M))
    return [round(duration, 6)] + [counters.get(key, "NA") for key in COUNTERS]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="local node TSV")
    parser.add_argument("output", help="fresh HDFS or local directory")
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--iterations", type=int, default=1)
    parser.add_argument("--reducers", type=int, default=1)
    parser.add_argument("--combiner", choices=["off", "on", "both"], default="off")
    parser.add_argument("--expected", type=Path, help="first iteration reference")
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if min(args.iterations, args.reducers) < 1:
        parser.error("positive iteration and reducer counts required")
    args.evidence.mkdir(parents=True, exist_ok=False)
    initial, structure, initial_mass = inspect_state([args.input])
    source = str(args.input.resolve())
    root = args.output.rstrip("/")
    if not root:
        parser.error("a fresh output directory is required")
    if args.local:
        Path(root).mkdir(parents=True, exist_ok=False)
        root = str(Path(root).resolve())
    else:
        subprocess.run(["hdfs", "dfs", "-mkdir", root], check=True)
        source = root + "/input.tsv"
        subprocess.run(["hdfs", "dfs", "-put", str(args.input), source], check=True)
    modes = ["off", "on"] if args.combiner == "both" else [args.combiner]
    with (args.evidence / "combiner_counters.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["environment", "input", "combiner", "reducers", "step", "vertices",
                         "dangling_mass", "L1", "seconds", *COUNTERS])
        for mode in modes:
            previous, mass, current = initial, initial_mass, source
            for step in range(1, args.iterations + 1):
                label = f"{mode}-{step:03d}"
                dest = f"{root}/{label}"
                log = args.evidence / (label + ".log")
                metrics = job(args, current, dest, mode, len(previous), mass, log)
                with tempfile.TemporaryDirectory() as tmp:
                    folder = Path(dest)
                    if not args.local:
                        subprocess.run(["hdfs", "dfs", "-get", dest + "/part-*", tmp], check=True)
                        folder = Path(tmp)
                    ranks, edges, next_mass = inspect_state(folder.glob("part-*"))
                if edges != structure:
                    raise ValueError("vertex set or adjacency changed")
                if step == 1 and args.expected:
                    reference = dict(line.split() for line in args.expected.read_text().splitlines())
                    if len(reference) != len(ranks) or any(
                            not abs(float(reference[str(i)]) - r) <= 1e-12 for i, r in enumerate(ranks)):
                        raise ValueError("reference mismatch")
                error = math.fsum(abs(a-b) for a, b in zip(previous, ranks))
                writer.writerow(["local" if args.local else "HDFS", args.input.name, mode,
                                 args.reducers, step, len(ranks), mass, error, *metrics])
                f.flush()
                print(dest, "L1", error, flush=True)
                previous, mass, current = ranks, next_mass, dest
                if error < 1e-8:
                    break
            if mode == "off":
                baseline = previous
            elif len(modes) == 2 and any(abs(a-b) > 1e-12 for a, b in zip(baseline, previous)):
                raise ValueError("combiner changed final ranks")


if __name__ == "__main__":
    main()
