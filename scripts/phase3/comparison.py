"""One-step solver and Hadoop timings, with validation outside timed scopes."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
from subprocess import check_output, run
import tempfile

FIELDS = ["dataset", "model", "workers", "iterations", "scope", "seconds", "rank_sum", "status"]
MANIFEST = Path("data/phase3/manifests/dataset_manifest.csv")


def native(data, mpi, work):
    name, path = data["dataset_name"], data["relative_path"]
    rank_dir = work / (name + "-native-ranks")
    output = check_output(["build/phase3/native_export", path, str(rank_dir)], text=True)
    values = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    n, edges = values["nodes"], values["edges"]

    def record(model, workers, seconds, total, count=n, size=edges):
        if count != data["logical_vertex_count"] or size != data["edge_count"]:
            raise ValueError("graph mismatch")
        if not math.isclose(float(total), 1, abs_tol=1e-8):
            raise ValueError("rank sum mismatch")
        return [name, model, workers, 1, "solver", seconds, total, "measured"]

    yield record("Serial", 1, values["sequential_seconds"], values["rank_sum"])
    yield record("OpenMP", 4, values["openmp_seconds"], values["rank_sum"])
    yield record("ThreadPool", 4, values["threadpool_seconds"], values["rank_sum"])
    if mpi:
        mpi_ranks = work / (name + "-mpi.tsv")
        output = check_output(["mpirun", "-np", "4", "build/phase3/mpi", "--graph", path,
                               "--damping", "0.85", "--tol", "1e-8", "--max-iter", "1",
                               "--verify", "--output", str(mpi_ranks)], text=True)
        result = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
        if not float(result["max_abs_difference"]) <= 1e-12:
            raise ValueError("MPI verification failed")
        yield record("MPI", 4, result["solver_seconds"], result["rank_sum"],
                     result["nodes"], result["edges"])
    else:
        yield [name, "MPI", 4, 1, "solver", "", "", "unavailable"]


def verify(data, folder, evidence):
    parts = sorted(folder.glob("part-*"))
    output = check_output(["build/phase3/verify", data["relative_path"], *parts], text=True)
    count, total, worst = output.split()
    if count != data["logical_vertex_count"]:
        raise ValueError("wrong vertex count")
    with (evidence / "combiner_counters.csv").open() as f:
        metrics, = csv.DictReader(f)
    if metrics["Map output records"] != str(int(count) + int(data["edge_count"])):
        raise ValueError("wrong map output count")
    print(data["dataset_name"], "maximum absolute rank error", worst, flush=True)
    (evidence / "verification.txt").write_text(output)
    return [data["dataset_name"], "Hadoop", "", 1, "job", metrics["seconds"], total,
            f'measured ({metrics["environment"]}, {metrics["reducers"]} reducers, combiner off)']


def hadoop(data, work, hdfs):
    name = data["dataset_name"]
    nodes = work / (name + ".tsv")
    evidence = work / (name + "-log")
    with open(data["relative_path"], "rb") as source, nodes.open("xb") as dest:
        run(["build/phase3/prepare", data["logical_vertex_count"], data["edge_count"]],
            stdin=source, stdout=dest, check=True)
    root = f"{hdfs.rstrip('/')}/{name}" if hdfs else str(work / (name + "-out"))
    command = ["scripts/phase3/run_streaming.sh", nodes, root, "--reducers", "2",
               "--evidence", evidence]
    run(command if hdfs else command + ["--local"], check=True)
    if hdfs:
        folder = work / (name + "-download")
        run(["hdfs", "dfs", "-get", root + "/off-001", folder], check=True)
    else:
        folder = Path(root) / "off-001"
    return verify(data, folder, evidence)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mpi", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--local", action="store_true")
    mode.add_argument("--hdfs", help="existing HDFS parent for new dataset directories")
    args = parser.parse_args()
    work = Path(tempfile.mkdtemp(dir="build/phase3", prefix="comparison-"))
    print("Results directory", work, flush=True)
    datasets = list(csv.DictReader(MANIFEST.read_text().splitlines()))
    with (work / "comparison.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(FIELDS)
        for data in datasets:
            path = data["relative_path"]
            print(path, flush=True)
            with open(path, "rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != data["sha256"]:
                    raise ValueError(path)
        writer.writerows(native(data, args.mpi, work))
            f.flush()
        for data in datasets:
            if args.local or args.hdfs:
                writer.writerow(hadoop(data, work, args.hdfs))
            else:
                writer.writerow([data["dataset_name"], "Hadoop", "", 1, "job", "", "", "not run"])
            f.flush()


if __name__ == "__main__":
    main()
