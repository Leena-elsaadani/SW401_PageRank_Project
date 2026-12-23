# Phase 2 – MPI scaling and performance evaluation

Scripts to measure strong and weak scaling of the MPI PageRank at 1, 2, 4 and 8
processes, and to compare it with the Phase 1 Sequential and OpenMP code on the
same input and parameters. Raw measurements are kept, and every summary and plot
can be rebuilt from them.

| File | Purpose |
|---|---|
| `benchmark_mpi.sh` | Reports the toolchain and builds `build/phase2/{mpi_pagerank, performance_harness, make_weak_scaling_datasets}` with the Phase 1 flags (`-std=c++17 -O3`) |
| `run_strong_scaling.sh` | Strong scaling: fixed input, MPI P = 1/2/4/8, plus Sequential and OpenMP T = 1/2/4/8 |
| `run_weak_scaling.sh` | Weak scaling: generates the per-P inputs if needed, then runs MPI P = 1/2/4/8 |
| `make_weak_scaling_datasets.cpp` | Builds deterministic weak-scaling inputs and their manifest |
| `scaling_runner.py` | Runs the experiments: warm-up/verification, shuffled repetitions, raw CSV, metadata, memory guard |
| `analyze_scaling.py` | Builds `summary.csv`, `summary.md`, `metrics.json` and the plots from `raw_runs.csv` |
| `test_scaling.py` | Unit and end-to-end tests (fake MPI; never writes to `results/`) |
| `../../../scripts/phase2/run_scaling.sh` | Shared entry point: `strong`, `weak` or `all` |

## Quick start

```bash
# 0. Toolchain (once). Ubuntu/WSL:
sudo apt install -y openmpi-bin libopenmpi-dev
#    Fedora:  sudo dnf install -y openmpi openmpi-devel
#             source /etc/profile.d/modules.sh && module load mpi/openmpi-x86_64
python3 -m pip install -r benchmarks/requirements.txt   # matplotlib

# 1. Check the tools and build the binaries (the MPI build needs Member 2's driver merged)
benchmarks/phase2/scaling/benchmark_mpi.sh --check
benchmarks/phase2/scaling/benchmark_mpi.sh

# 2. Preview what will run, with no execution
scripts/phase2/run_scaling.sh strong --dry-run
scripts/phase2/run_scaling.sh weak --dry-run

# 3. Run the experiments (one at a time, on an otherwise idle machine)
scripts/phase2/run_scaling.sh strong                 # data/samples/livejournal_100MB.txt
scripts/phase2/run_scaling.sh weak

# 4. Rebuild the summary and plots for any run directory
python3 benchmarks/phase2/scaling/analyze_scaling.py results/phase2/scaling/strong/<run_id>

# Tests
python3 -m unittest discover -s benchmarks/phase2/scaling -p "test_*.py" -v
```

Useful runner options (append them to any of the commands above):
- `--repetitions N` (default 5)
- `--warmups N` (default 1)
- `--processes 1,2,4`
- `--threads 1,2,4,8`
- `--no-phase1`
- `--tol`, `--max-iter`, `--damping`
- `--launcher-args "..."`
- `--timeout S`
- `--allow-low-memory`
- `--no-verify`

For strong scaling on another input, pass the dataset path first, for example
`run_strong_scaling.sh data/samples/livejournal_500MB.txt`.

## MPI executable contract (agreement needed with Member 2)

The runner launches the MPI program as:

```
mpirun -np P [launcher args] build/phase2/mpi_pagerank \
    --graph <edge_list> --damping 0.85 --tol 1e-6 --max-iter 100 [--verify]
```

These are the same flag names as the Phase 1 `sequential_pagerank` and
`openmp_pagerank` command-line tools. **Only rank 0** prints `key=value` lines
to stdout. Any other lines are ignored. The exit status is 0 on success.

| Key | Required | Meaning |
|---|---|---|
| `processes` | yes | `MPI_Comm_size`; must equal P |
| `nodes`, `edges` | yes | global graph size |
| `iterations` | yes | iterations performed (agreed on by all ranks) |
| `error` | yes | final global L1 difference (the Phase 1 metric) |
| `converged` | yes | `true` if `error < tol` |
| `rank_sum` | yes | sum of all final ranks (checked: \|sum − 1\| ≤ max(10·tol, 1e-8)) |
| `solver_seconds` | yes | iteration time only: `MPI_Barrier`, then `MPI_Wtime` around the iteration loop, then the **max across ranks**. Excludes file loading and partitioning |
| `max_abs_difference` | with `--verify` | max \|r_mpi − r_seq\| over all vertices, where r_seq is the Phase 1 `sequential::ComputePageRank` result on the same graph and parameters (computed on rank 0 after the timed loop) |
| `load_seconds`, `partition_seconds` | optional | max across ranks |
| `communication_seconds`, `computation_seconds` | optional | time inside MPI exchange/collective calls versus local compute during the loop, max across ranks; enables the breakdown plot |
| `local_edges_min`, `local_edges_max`, `ghost_vertices_total` | optional | partition balance and communication volume |
| `peak_rss_kib` | optional | max `getrusage` across ranks |

How results are judged:
- A missing required key gives `parse_error`.
- `--verify` runs whose output has no `max_abs_difference` are recorded as `verification_unsupported`.
- In both cases the configuration is excluded from speedup figures, so nothing unverified is published.

## Experiment design

**Common parameters** (identical to the Phase 1 benchmark in `benchmarks/README.md`):
- damping 0.85
- tolerance 1e-6 (L1)
- at most 100 iterations
- comparison tolerance 1e-6
- seed 4013

**Per configuration:**
1. MPI only: one *verify* run with `--verify`. It doubles as the warm-up, and a
   failed verification skips that configuration's measured runs.
2. Any further warm-ups.
3. *N* measured runs. All configurations' measured runs are shuffled together
   using the recorded seed, so slow drift such as heat or background load is
   spread across configurations.

**Timing.** The headline metric is `elapsed_seconds`, which is iteration-only
solver time:
- MPI: `MPI_Wtime`
- Phase 1 harness: `steady_clock`

The runner also records `process_wall_seconds` end to end, which includes
`mpirun` launch, file loading and partitioning. The two are reported separately
on purpose.

**Statistic.** Median of successful measured runs, with min and max as error
bars and the coefficient of variation (CV) in `summary.csv`.

**Formulas:**
- Strong scaling: S(p) = T(1)/T(p) for the same implementation, and E(p) = S(p)/p.
- Speedup against Phase 1: S_seq(p) = T_sequential/T(p).
- Karp–Flatt: e = (1/S − 1/p)/(1 − 1/p).
- Weak scaling: E_w(p) = T(1)/T(p), where the ideal value is 1.

**Environment and placement.**
- MPI ranks get `OMP_NUM_THREADS=1`.
- On Open MPI the runner adds `--bind-to core --map-by core` by default.
- OpenMP runs use the Phase 1 settings (`OMP_PLACES=cores`, `OMP_PROC_BIND=close`).
- All ranks run on **one host**. The report must call this *single-host
  multi-process scaling*, not multi-node scaling.

**Memory guard.** Rank 0 loads the full `sequential::Graph`, builds contiguous
edge-balanced destination partitions, and sends each rank only its local
incoming CSR and ghost metadata. Other ranks do not read the full input. The
runner uses `memory_factor × input bytes` as a host-wide heuristic (default
factor 2.5) for root's graph plus temporary partition payloads. It skips a
configuration if this estimate plus the 1 GiB reserve exceeds reported free
memory, unless `--allow-low-memory` is given. This remains an estimate; it does
not guarantee that every MPI or OS allocation will succeed.

| Input | Size | Default estimate (factor 2.5) |
|---|---|---|
| 100 MiB sample | 104.9 MB | ≈ 0.25 GiB |
| 500 MiB sample | 524 MB | ≈ 1.22 GiB |
| Full graph | 1.01 GB | ≈ 2.36 GiB |

The process count does not multiply this host-wide estimate because one graph
load is partitioned across ranks. Root-side temporary allocations and MPI
buffers may still increase actual peak memory.

### Strong scaling workload

The default input is `data/samples/livejournal_100MB.txt`:
- 8,015,157 edges and 4,847,571 nodes (node count is max ID + 1)
- a **prefix** of the original edge order, not a random sample

It is the input Phase 1 already reported Sequential and OpenMP results for, and
it fits in memory at P = 8. Use the 500 MiB prefix only on machines with
≥ 12 GiB free.

### Weak scaling workload

`make_weak_scaling_datasets` takes a source edge list (by default the cleaned
full graph) and, for each P, builds the subgraph G_P induced by the vertex-ID
prefix [0, V_P). An edge is kept only if both of its endpoints are < V_P. V_P is
the smallest bound for which G_P has at least P × E_rank edges.

- **Deterministic and nested.** G_1 ⊂ G_2 ⊂ G_4 ⊂ G_8. The inputs are not random
  samples and not disjoint shards.
- **Preserved from the source.** Edge direction, duplicate edges, self-loops and
  input order.
- **Cut edges.** Edges with exactly one endpoint ≥ V_P are **filtered**, and
  their count is recorded as `cut_edges_filtered`.
- **Real communication.** Edges between vertices owned by different ranks inside
  [0, V_P) are kept, so MPI still exchanges ghost ranks as it would on the full graph.
- **Default size.** E_rank = 2,000,000 (`WEAK_EDGES_PER_PROCESS`), which fits
  16 GiB at P = 8. With `WEAK_EDGES_PER_PROCESS=auto`, E_rank = |E|/8 ≈ 8.62 M,
  which makes G_8 the full graph.

Generated inputs for the default E_rank = 2 M (source: full LiveJournal, 68,993,773 edges):

| P | V_P (= nodes) | edges | edges/process | nodes/process | cut edges filtered |
|---:|---:|---:|---:|---:|---:|
| 1 | 104,529 | 2,000,019 | 2,000,019 | 104,529 | 11,065,436 |
| 2 | 183,344 | 4,000,032 | 2,000,016 | 91,672 | 15,605,444 |
| 4 | 326,574 | 8,000,054 | 2,000,014 | 81,644 | 19,774,376 |
| 8 | 598,871 | 16,000,172 | 2,000,022 | 74,859 | 23,013,766 |

Edges per process are constant to within 0.002 %. Vertices per process fall by
about 28 % from P = 1 to P = 8, because low vertex IDs are denser. The
per-vertex work (dangling sum, L1 error, rank update) therefore shrinks slightly
as P grows, which favours larger P a little. The report should state this when
explaining deviations from ideal weak scaling.

## Outputs

- **`results/phase2/scaling/<strong|weak>/<run_id>/`**
  - `raw_runs.csv`: one row per attempt, including warm-ups, verification runs, failures and skips
  - `environment.json`
  - `datasets.json`: path, bytes, SHA-256
  - `weak_manifest.json`: weak scaling only
  - `run_manifest.json`
  - `logs/`
  - `summary.csv`, `summary.md`, `metrics.json`
- **`plots/phase2/scaling/<strong|weak>/<run_id>/`**
  - Strong: `strong_runtime.png`, `strong_speedup.png`, `strong_efficiency.png`, `comparison_vs_sequential.png`
  - Weak: `weak_runtime.png`, `weak_efficiency.png`
  - `<experiment>_mpi_breakdown.png`, only when communication and computation times are reported

**`raw_runs.csv` columns.** They follow the guide's section 8 format:
- `experiment`, `implementation`, `processes`, `threads`
- `nodes`, `edges`, `dataset_id`
- `iterations`, `tolerance`, `max_iterations`, `run_id`
- `elapsed_seconds`, `communication_seconds`, `computation_seconds`
- `correctness_error`, `rank_sum`
- `host`, `compiler`, `mpi_version`, `notes`

The runner adds:
- `phase`, `repetition`, `execution_order`
- `process_wall_seconds`, `load_seconds`, `partition_seconds`
- partition-balance fields, `peak_rss_kib`
- `verification`, `outcome`, `exit_status`, `command`, `log_path`

**`outcome` values:**
- `success`
- `parse_error`
- `process_mismatch`, `thread_mismatch`
- `non_converged`
- `rank_sum_invalid`
- `numerical_mismatch`
- `verification_unsupported`, `skipped_verification_failed`
- `memory_skipped`
- `timed_out`
- `abnormal_exit`
- `launch_failed`

Raw CSVs are never edited by hand. To discard a bad run, rerun it and explain
why in the report.
