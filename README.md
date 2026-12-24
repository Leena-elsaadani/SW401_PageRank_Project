# SW401 – PageRank on LiveJournal

## 1. Project Overview

This project focuses on implementing and evaluating the PageRank algorithm using the SNAP LiveJournal social network dataset as part of the SW401 – Parallel and Distributed Systems course.

The project explores sequential and parallel implementations of PageRank and investigates their performance, scalability, and memory behavior.

The main objectives are:

- Implement a sequential PageRank algorithm using C++.
- Develop a parallel PageRank implementation using OpenMP.
- Evaluate performance using different thread counts.
- Analyze execution time, speedup, and parallel efficiency.
- Investigate memory hierarchy, cache behavior, and data locality.

## 2. Dataset

**Dataset:** SNAP LiveJournal Social Network

**Official source:**  
https://snap.stanford.edu/data/soc-LiveJournal1.html

### Original Dataset Statistics

| Property | Value |
|---|---:|
| Number of nodes | 4,847,571 |
| Number of edges | 68,993,773 |
| Dataset type | Directed graph |

The dataset represents the LiveJournal online social network.

The original dataset is not stored in this repository because of its large size. Each team member can download it from the official SNAP source and run the preprocessing script.

## 3. Preprocessing

The preprocessing script is located at:

`preprocessing/preprocess.py`

It performs the following operations:

- Reads the original edge-list dataset.
- Skips comment lines and blank lines.
- Validates edge records.
- Generates a cleaned edge-list dataset.
- Creates smaller sample datasets for testing.

### Preprocessing Results

| Dataset | Edges | File size |
|---|---:|---:|
| Cleaned dataset | 68,993,773 | 1,011,604,076 bytes |
| 100 MB sample | 8,015,157 | 104,857,589 bytes |
| 500 MB sample | 37,672,977 | 524,287,992 bytes |

No invalid records were found during preprocessing.

Generated datasets are kept locally and excluded from GitHub because of their size.

## 4. Development Environment

The project is developed and tested using the following environment:

- Operating System: Ubuntu 24.04 (WSL2)
- C++ Compiler: G++ 13.3.0
- Parallel Programming: OpenMP
- Python: Python 3
- Version Control: Git and GitHub
- IDE: Visual Studio Code

## 5. Repository Structure

```text
SW401_Project/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── samples/
│
├── preprocessing/
│   └── preprocess.py
│
├── src/
│   ├── sequential/
│   └── openmp/
│
├── tests/
│
├── benchmarks/
│
├── results/
│
├── plots/
│
├── report/
│
├── .gitignore
└── README.md
```

### Folder Description

| Folder | Purpose |
|---|---|
| `data/` | Stores the raw, processed, and sample datasets locally. |
| `preprocessing/` | Contains scripts for dataset preprocessing. |
| `src/sequential/` | Contains the sequential PageRank implementation. |
| `src/openmp/` | Contains the OpenMP parallel implementation. |
| `tests/` | Contains correctness and validation tests. |
| `benchmarks/` | Contains benchmarking scripts and experiment configurations. |
| `results/` | Stores experimental results and measurements. |
| `plots/` | Stores performance graphs and visualizations. |
| `report/` | Contains project documentation and the final report. |

## 6. PageRank Algorithm

PageRank measures the importance of nodes in a directed graph.

The PageRank equation is:

\[
PR(v) = \frac{1-d}{N} + d\sum_{u \rightarrow v}\frac{PR(u)}{outdegree(u)}
\]

Where:

- \(PR(v)\): PageRank score of node \(v\).
- \(d\): Damping factor, typically 0.85.
- \(N\): Total number of nodes.
- \(u \rightarrow v\): An edge from node \(u\) to node \(v\).
- \(outdegree(u)\): Number of outgoing edges from node \(u\).

Dangling nodes (nodes with no outgoing edges) must also be handled by redistributing their rank equally among all nodes.

## 7. Quick Start

Build the sequential and OpenMP implementations from the project root:

```bash
g++ -std=c++17 -O3 src/sequential/graph.cpp src/sequential/pagerank.cpp src/sequential/main.cpp -I src/sequential -o sequential_pagerank
g++ -std=c++17 -O3 -fopenmp src/sequential/graph.cpp src/sequential/pagerank.cpp src/openmp/pagerank_omp.cpp src/openmp/main.cpp -I src -I src/openmp -I src/sequential -o openmp_pagerank
```

Run the reproducible correctness tests:

```bash
./tests/run_tests.sh
```

Run the reproducible sequential/OpenMP performance benchmarks (GCC with OpenMP and Python/Matplotlib required):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r benchmarks/requirements.txt
python3 benchmarks/run_performance.py --dataset tests/data/tiny_graph.txt
python3 benchmarks/run_performance.py --repetitions 5
```

On Ubuntu/WSL, install `python3-full` first if venv/pip is unavailable. The tiny graph command validates the workflow only; it is not a LiveJournal performance result. Normal runs write `generated_report.md` inside each unique results run directory and never overwrite the hand-authored report. Use `--update-report` only when intentionally replacing it. The benchmark explicitly passes the required `1e-6` tolerance; the sequential/OpenMP CLI defaults remain `1e-8`. See [`benchmarks/README.md`](benchmarks/README.md) for setup, output locations, resource checks, and full-dataset commands.

Run PageRank on the cleaned dataset or a sample:

```bash
./sequential_pagerank --graph data/processed/livejournal_clean.txt --damping 0.85 --tol 1e-8 --max-iter 100
./openmp_pagerank --graph data/samples/livejournal_100MB.txt --damping 0.85 --tol 1e-8 --max-iter 100 --threads 4
```

The sequential and OpenMP implementations use the same damping factor, tolerance, and convergence criterion, and they are validated against each other on small directed graphs.

## 8. Team

**Course:** SW401 – Parallel and Distributed Systems

**Team size:** 4 members

All team members contribute to the implementation, testing, performance evaluation, and final project documentation.

## 9. Reproduction guide for all phases and bonuses

Run from the repository root on Linux/WSL. The commands below use existing local
dependencies; the optional Hadoop setup downloads pinned project-local Java and
Hadoop Streaming dependencies, but does not configure a distributed cluster.

### Phase 1: preprocessing, native models, schedules and measurements

```bash
python3 tests/test_preprocessing.py
bash tests/run_tests.sh
python3 benchmarks/run_performance.py --dataset data/samples/livejournal_100MB.txt --repetitions 3
python3 benchmarks/run_thread_pool_benchmark.py data/samples/livejournal_100MB.txt --repetitions 3
python3 benchmarks/run_openmp_scheduling.py data/samples/livejournal_100MB.txt --threads 4 --repetitions 3
```

The OpenMP scheduling runner measures static/dynamic/guided with chunks 1, 8,
64 and 256. Each benchmark creates a unique result directory. Review the
runner's memory guard before requesting 500 MiB or the full graph; a blocked
configuration is recorded, not treated as a timing.

### Phase 2: MPI, scaling and communication

```bash
benchmarks/phase2/scaling/benchmark_mpi.sh
tests/phase2/mpi_pagerank/run_tests.sh 1 2 3 4
NP=4 GRAPH=data/samples/livejournal_100MB.txt scripts/phase2/run_mpi.sh --verify
scripts/phase2/run_communication.sh
python3 scripts/phase2/analyze_communication.py --output-dir results/phase2/communication/my-analysis
```

`scripts/phase2/hostfile` defaults to `localhost slots=8`. `NP` accepts 1, 2,
4 or 8. Current MPI launches have rank 0 load and distribute edge-balanced
contiguous destination partitions; all ranks still share one host unless the
hostfile is deliberately changed to real hosts with MPI credentials. The
communication results in this repository were collected separately from the
current WSL2 PageRank scaling host.

### Phase 3: Hadoop Streaming / LocalJobRunner

```bash
scripts/phase3/setup_local.sh
export PATH="$PWD/build/deps/jdk4py/java-runtime/bin:$PATH"
scripts/phase3/build_streaming.sh
python3 -m unittest discover -s tests/phase3/mapreduce_testing -v
python3 tests/phase3/streaming/test_pipeline.py
python3 tests/phase3/streaming/test_hadoop.py
```

The Hadoop tests execute with LocalJobRunner. To run a fixture PageRank job,
use a fresh output and evidence directory:

```bash
run_dir=$(mktemp -d "$PWD/build/phase3/page-rank-XXXXXX")
scripts/phase3/run_streaming.sh data/phase3/fixtures/tiny_graph_nodes.tsv \
  "$run_dir/output" --local --reducers 2 --evidence "$run_dir/evidence" \
  --expected data/phase3/fixtures/expected_one_iteration.tsv
```

The end-to-end three-size comparison command is
`scripts/phase3/run_comparison.sh --local --mpi`; it uses the manifest's 100
MiB, 500 MiB and full cleaned datasets, runs one update, validates per-vertex
Hadoop output against Sequential, and now exports one-update Sequential,
OpenMP and thread-pool rank files. MPI is included when `mpic++` and `mpirun`
are present. Native timers measure solver work; Hadoop timing includes job
startup, Streaming execution, shuffle and output. LocalJobRunner is not a
distributed-cluster measurement.

### Optional TCP query service

```bash
bash scripts/phase2/build_query_service.sh
build/query/pagerank_query_server --graph data/samples/livejournal_100MB.txt --port 4010
python3 scripts/phase2/query_client.py 127.0.0.1 4010 0
python3 -m unittest discover -s tests/phase2 -p 'test_query_service.py' -v
```

The service computes PageRank once at startup and accepts loopback `GET <id>`
requests. The regression suite uses a tiny graph and loopback sockets.

### Optional top-k PageRank job

```bash
TOPK_OUT=$(mktemp "$PWD/build/phase3/topk-XXXXXX.tsv")
scripts/phase3/run_topk.sh data/phase3/fixtures/tiny_graph_nodes.tsv 3 "$TOPK_OUT" --local
cat "$TOPK_OUT"
PATH="$PWD/build/deps/jdk4py/java-runtime/bin:$PATH" \
  python3 -m unittest discover -s tests/phase3/streaming -p 'test_bonus_jobs.py' -v
```

The local command invokes Hadoop Streaming/LocalJobRunner when the pinned
runtime is configured. `--pipeline` is a Python local pipeline check and does
not count as Hadoop execution. The top-k job and query service have no
distributed-cluster test claim.

### Demo and presentation material

The Phase 1 two-minute video script, existing Phase 2 script and final
presentation/demo outline are in `report/phase1/video_script.md`,
`report/phase2/demo_two_minutes.md` and `report/final_presentation_outline.md`.
They are scripts/outlines, not recordings. The team must record and present the
actual demos.


**Project:** PageRank on LiveJournal  
**Course:** SW401 – Parallel and Distributed Systems

## Phase 3 — Hadoop Streaming

[Member 4 build, test and cluster instructions](scripts/phase3/README.md) cover the
C++ tasks, global dangling mass, optional combiner, convergence and four-model
comparison. The [experiment report](report/phase3_member4_streaming.md) explains
the timing scopes and what the local Hadoop runs establish.
