# Phase 3 Streaming runbook

Run commands from the repository root on Linux. Use Python 3.11+, Bash,
a C++17 compiler with floating-point `from_chars`, GCC with OpenMP for the
benchmarks, and an MPI C++ compiler and launcher for MPI. Build on a system
compatible with the worker nodes. Earlier phase binaries and data are unchanged.

## Local setup and correctness

The optional local setup downloads nine pinned Maven jars, Temurin Java 17 and
MPICH into ignored build directories. It needs pip, curl and sha256sum. It does
not start services. Use a fresh build environment for this setup.

```bash
scripts/phase3/setup_local.sh
export PATH="$PWD/build/deps/jdk4py/java-runtime/bin:$PWD/build/mpi/bin:$PATH"
scripts/phase3/build_streaming.sh
python3 -m unittest discover -s tests/phase3/mapreduce_testing
python3 tests/phase3/streaming/test_pipeline.py
python3 tests/phase3/streaming/test_hadoop.py
```

The last suite uses Hadoop LocalJobRunner with two reducers. It checks three
iterations against an independent calculation and checks early convergence on
an all-dangling graph. The standalone pipeline test splits the mapper output
into two groups of records and exercises zero, one and two combine passes.

To inspect a single iteration directly, run the following in Bash. The fixture
has seven vertices and two dangling ranks of 1/7 each.

```bash
set -o pipefail
build/phase3/mapper < data/phase3/fixtures/tiny_graph_nodes.tsv |
  LC_ALL=C sort -t $'\t' -k1,1 |
  build/phase3/combiner |
  build/phase3/reducer 7 0.2857142857142857
```

Remove the combiner line to disable it. Hadoop groups by the first tab-delimited
field using text keys. The tasks require consecutive equal keys and make no
assumptions about the order of values.

## Record contract

The [dataset contract](../../data/phase3/README.md) defines directed outgoing
adjacency. All separators below are tabs. IDs are canonical decimal integers
from 0 through N−1. The empty final field on a zero-degree row is required.

| Stage | Fields |
| --- | --- |
| Node input and reducer output | ID, rank, out-degree, comma-separated destinations |
| Structure from mapper | ID, S, previous rank, out-degree, destinations |
| Contribution from mapper | destination ID, C, rank divided by out-degree |
| Combiner output | same tags, with contributions summed per local group |

The production sources are [mapper.cpp](../../src/hadoop/mapper.cpp),
[combiner.cpp](../../src/hadoop/combiner.cpp) and
[reducer.cpp](../../src/hadoop/reducer.cpp). Every source emits its structure,
even with no edges. Every edge contributes separately, including duplicate
edges and self-loops. A combiner can see contributions alone. Each reducer
group must have exactly one structure. Ranks use 17 significant digits.

The driver checks contiguous IDs, rank sum within 1e-8 of one, and per-ID
structure fingerprints. Before launching a job it sums the previous ranks of
all dangling vertices across the complete state. Every reducer receives the
same N and mass D and calculates (0.15 + 0.85 D)/N + 0.85 times incoming mass.
The next input is the previous job's output directory. The default is one
iteration. With `--iterations 100`, processing stops at global L1 change below
1e-8 or after 100 steps. A supplied `--expected` file checks the first step to
absolute tolerance 1e-12 per vertex.

## Paired job and evidence

Use a new output directory and evidence directory for every run. Logs include
the command line, Hadoop messages and counters. CSV timing starts at job
submission from the client and includes JVM startup, job execution and exit.
Input conversion, HDFS upload, result retrieval and validation are outside it.

```bash
run=$(mktemp -d "$PWD/build/phase3/fixture-XXXXXX")
scripts/phase3/run_combiner_experiment.sh data/phase3/fixtures/tiny_graph_nodes.tsv \
  "$run/output" --local --reducers 2 --evidence "$run/logs" \
  --expected data/phase3/fixtures/expected_one_iteration.tsv
cat "$run/logs/combiner_counters.csv"
```

For one setting use `run_streaming.sh` with `--combiner off` or `--combiner on`.
The paired wrapper runs off then on using the same input and reducer count.
Counters missing from Hadoop logs are recorded as NA.

## Cluster handoff

Use a configured Hadoop client with HDFS and YARN access, the cluster's
Streaming jar and an existing writable HDFS parent. Confirm the filesystem
and framework before launching. The driver uploads a local node TSV once.
It downloads all output parts for each global check. This costs a full state
transfer per iteration and requires local disk and memory proportional to the
graph. The approach favors simple verification for the representative job.

```bash
scripts/phase3/build_streaming.sh
export STREAMING_JAR=$(find "$HADOOP_HOME/share/hadoop/tools/lib" -name 'hadoop-streaming-*.jar' -print -quit)
test -f "$STREAMING_JAR" || exit 1
hadoop version
hdfs getconf -confKey fs.defaultFS
yarn node -list
base="/user/$USER/phase3-$(date +%s)"
hdfs dfs -mkdir -p "$base"
scripts/phase3/run_combiner_experiment.sh data/phase3/fixtures/tiny_graph_nodes.tsv \
  "$base/tiny" --reducers 2 --evidence "build/phase3/cluster-$(date +%s)" \
  --expected data/phase3/fixtures/expected_one_iteration.tsv
hdfs dfs -cat "$base/tiny/on-001/part-*"
```

## Three-size comparison

Supply all three cleaned edge lists at the [manifest paths](../../data/phase3/manifests/dataset_manifest.csv).
The comparison verifies SHA-256 before benchmarking. The converter uses the
manifest vertex count so missing sources and isolates remain present. Allow
several GB for node tables, job outputs and temporary shuffle files.

```bash
bash tests/phase3/data_validation/run_tests.sh
scripts/phase3/run_comparison.sh --local
# On the cluster after the fixture passes, use this instead
scripts/phase3/run_comparison.sh --hdfs "$base"
```

Without either flag the script runs native models only. It reports a fresh
directory under `build/phase3` with comparison.csv, per-dataset job logs,
counters and verification.txt (vertex count, rank sum, maximum absolute error).
MPI is marked unavailable if its compiler or launcher is missing. The verifier
recomputes the sequential result outside the timed job. It requires every
vertex exactly once and a maximum absolute error of 1e-12 or less.

## Optional second analysis job: top-k PageRank

The brief permits a second MapReduce job to extend the analysis without
prescribing a metric. This project interpretation selects the top K PageRank
vertices from node-state TSV input. For Hadoop LocalJobRunner execution using
the project-local pinned JARs:

```bash
PATH="$PWD/build/deps/jdk4py/java-runtime/bin:$PATH" \
  scripts/phase3/run_topk.sh data/phase3/fixtures/tiny_graph_nodes.tsv 3 \
  /tmp/top-three.tsv --local
```

Use `--pipeline` to run mapper, local sort, and reducer without Hadoop. For a
configured cluster, set `STREAMING_JAR` and pass `--hadoop`. The global top-k
reducer is intentionally single-reducer. See `docs/bonus_features.md` for
record semantics and LocalJobRunner evidence.

Latest verification: the existing PageRank integration suite passed 2/2 and
the top-k LocalJobRunner suite passed 4/4 using project-local Hadoop 3.4.2
artifacts and Java 17.0.9. Logs, actual fixture output, and artifact hashes are
indexed in [`report/FINAL_EVIDENCE_INDEX.md`](../../report/FINAL_EVIDENCE_INDEX.md).
These are LocalJobRunner results; distributed HDFS/YARN PageRank execution was
not verified.
