# Phase 2 – MPI PageRank and distributed data preparation

## Scope

Phase 2 extends the project's directed LiveJournal PageRank work from a shared-memory implementation to distributed-memory execution with MPI. It contains a graph partitioning module, an MPI PageRank solver, communication microbenchmarks, and scaling experiment tooling.

The sequential graph representation is incoming-edge CSR. For an edge `u -> v`, the global source ID `u` appears in destination row `v`; this orientation is retained by the MPI partitions.

## Components and responsibilities

| Component | Responsibility | Main files |
|---|---|---|
| Graph partitioning and local graph preparation (Member 1) | Edge-balanced contiguous destination ownership; local incoming CSR rows; local out-degrees; unique remote-source (ghost) metadata | `src/mpi/partitioning/partition.h`, `partitioner.h`, `partitioner.cpp` |
| Distributed PageRank (Member 2) | Ghost exchange planning, iterative distributed PageRank, global result gathering, CLI and comparison with the Phase 1 solver | `src/mpi/pagerank/mpi_pagerank.h`, `mpi_pagerank.cpp`, `main.cpp` |
| MPI communication experiments (Member 3) | Ping-pong latency/bandwidth and blocking/nonblocking communication comparison | `benchmarks/phase2/communication/`, `scripts/phase2/run_communication.sh` |
| Scaling experiments | Strong and weak scaling runners, dataset generation, result analysis and plots. The repository documentation describes this workstream but does not name its owner explicitly. | `benchmarks/phase2/scaling/`, `scripts/phase2/run_scaling.sh` |
| Memory analysis (Member 4) | Memory hierarchy experiments and profiling guidance/results | `report/member4_memory_analysis.md`, `benchmarks/memory/` |

Integration is shared across these components: the MPI solver consumes Member 1's `Partition`, correctness checks compare against Phase 1, and experiment runners consume the MPI executable's CLI/output contract.

## Partitioning interface

`CalculateOwnershipRange(N, P, rank)` remains the uniform-vertex helper for existing callers and tests. The production MPI driver uses `BuildEdgeBalancedBoundaries(graph, P)` and `BuildEdgeBalancedPartition(...)` to set contiguous destination boundaries at cumulative incoming-edge targets. Rows are not split, so exceptionally high-degree rows can still create imbalance. Empty graphs and empty ranges are supported.

`DetermineOwnerRank(N, P, global_vertex)` maps a valid global ID to its owner. `BuildPartition(graph, P, rank)` copies only the incoming CSR rows for locally owned destination vertices. The partition keeps global source IDs in `column_indices`; row `i` corresponds to global destination `local_start + i`. `local_out_degree` follows this same local vertex order.

Remote source vertices used by local rows appear once in `ghost_vertices`. Matching positions in `ghost_owner_ranks` and `ghost_out_degree` provide their owners and global out-degrees. Member 2 maps global source IDs to local or ghost slots for iteration access.

The partition builder accepts a complete `sequential::Graph`, but the current driver loads it on rank 0 only. Rank 0 builds partitions and sends each process only its local CSR arrays, ownership boundaries and ghost metadata. Root temporarily retains the full graph and partition payloads during distribution; other ranks do not read the full input file.

## Distributed PageRank

The MPI solver builds a ghost exchange plan once: ranks identify which remote values they need and which values they must provide. During each iteration, requested previous ranks are exchanged point-to-point, owned vertices are updated from local and ghost sources, and MPI reductions combine global convergence error and dangling mass. The update formula, dangling-node redistribution, L1 convergence rule, and iteration limit follow the Phase 1 sequential solver. The CLI's optional `--verify` mode compares the MPI result against that solver.

The MPI PageRank documentation reports coverage for dangling and isolated vertices, self-loops, duplicate edges, empty graphs, `N < P`, invalid parameters, and mismatched partitions. The test runner builds and runs its correctness and CLI checks at process counts 1, 2, 3, and 4 by default.

## Experiments and recorded results

### Communication microbenchmarks

The checked-in ping-pong summary records 1,000 samples per message size. Its median effective bandwidth peaks at about **13.22 GB/s for 256 KiB**, then is about **8.75 GB/s for 1 MiB**. Small-message latency is estimated as half the round-trip time and is not perfectly monotonic.

The repeated blocking/nonblocking comparison records 500 samples for 16, 64, and 256 KiB. Median total times are close: blocking/nonblocking are respectively 1.159/1.161 ms, 1.166/1.163 ms, and 1.188/1.186 ms. These runs do not show a consistent nonblocking advantage. The benchmark documentation notes that results were collected in a shared Codespaces environment, so they should be interpreted with timing variability in mind.

Raw CSVs, summaries, and plots are under `results/phase2/communication/`.

### Scaling

The repository provides strong and weak scaling runners and an analysis pipeline for MPI process counts 1, 2, 4, and 8. Historical equal-vertex runs and new edge-balanced 100 MiB strong/weak experiments are preserved in `results/phase2/scaling/edgebalanced_100mb_20261223/` and `results/phase2/scaling/weak_edgebalanced_20261223/`. The new runs contain three repetitions at all four process counts, including P=8. All are single-host multi-process experiments, not multi-node scaling.

The scaling guide estimates root-side host memory at approximately 2.5 times the input file size rather than multiplying that estimate by P. Edge-balanced contiguous partitions reduce (but cannot eliminate) unequal edge counts because a destination CSR row remains indivisible.

## Build, run, and validation

Install an MPI implementation and build the Phase 2 executable and experiment tools:

```bash
benchmarks/phase2/scaling/benchmark_mpi.sh
```

Run MPI PageRank against the tiny graph and compare with the sequential solver:

```bash
mpirun -np 4 build/phase2/mpi_pagerank \
  --graph tests/data/tiny_graph.txt --damping 0.85 --tol 1e-6 \
  --max-iter 100 --verify
```

Run the correctness suites and Phase 2 experiments with:

```bash
tests/phase2/mpi_pagerank/run_tests.sh
./scripts/phase2/run_communication.sh
scripts/phase2/run_scaling.sh strong
scripts/phase2/run_scaling.sh weak
```

The partitioning module can be tested independently without MPI:

```bash
g++ -std=c++17 -Wall -Wextra -Wpedantic -O2 \
  src/sequential/graph.cpp src/mpi/partitioning/partitioner.cpp \
  tests/phase2/partitioning/test_partitioning.cpp \
  -I src/sequential -I src/mpi/partitioning -o /tmp/test_partitioning
/tmp/test_partitioning
```

For this report, the standalone partitioning test printed `All partitioning tests passed.` and `./tests/run_tests.sh` printed `All PageRank tests passed.` The MPI runner compiled its binaries, but its MPI jobs could not start in the current restricted environment: Open MPI reported that socket creation was denied and the PMIx listener could not start. That attempt is an environment launch failure, not a passing MPI integration run. The scaling experiments were not run for this report.

## Limitations and interpretation

- Each MPI rank loads the full graph before partitioning, so peak memory grows with process count. The scaling runner includes a memory guard; this is not a distributed input-loading implementation.
- Equal vertex counts do not guarantee equal edge counts. Use the recorded per-rank edge statistics when interpreting load balance.
- Communication microbenchmarks characterize their measured environment; they do not by themselves predict PageRank application speedup.
- No scaling measurements are currently recorded under `results/phase2/scaling/`.
- MPI integration validation should be rerun on a host where the MPI runtime can initialize its process manager and sockets.
