# Phase 2 – Distributed MPI PageRank (Member 2)

Distributed PageRank over MPI, using edge-balanced contiguous destination ranges
(`src/mpi/partitioning`). It produces the same vector as the Phase 1
`sequential::ComputePageRank` (same formula, damping, L1 convergence test and
iteration count). The tests check this to 1e-12 per vertex; the runs recorded
below matched exactly.

| File | Purpose |
|---|---|
| `mpi_pagerank.h/.cpp` | Solver: `BuildGhostExchangePlan`, `ComputeMpiPageRank`, `GatherGlobalRanks` |
| `main.cpp` | `mpi_pagerank` executable (CLI and output contract of `benchmarks/phase2/scaling/README.md`) |
| `../../../tests/phase2/mpi_pagerank/test_mpi_pagerank.cpp` | MPI correctness suite (13 tests) |
| `../../../tests/phase2/mpi_pagerank/run_tests.sh` | Builds the suite and runs it at P = 1, 2, 3, 4, then checks the CLI contract |

## Algorithm

Each rank owns the vertices `[local_start, local_end)` and their incoming-edge
CSR rows, taken from `Partition`. Sources owned by other ranks are *ghosts*.

**Setup (once, collective)**
1. `MPI_Alltoall`: every rank tells each owner how many of its vertices it needs.
2. `MPI_Alltoallv`: every rank sends the requested ghost IDs to their owners.
   From this each owner learns what to send to whom each iteration. Only peers
   that share edges exchange messages.
3. The CSR source columns are remapped to indexes in one array, `[local | ghost]`,
   so the inner loop does no lookups.
4. `MPI_Allreduce` computes the initial dangling mass.

**Each iteration**

| Step | Operation | MPI |
|---|---|---|
| 1 | Pack the previous ranks requested by peers, then post receives and sends | `MPI_Irecv` / `MPI_Isend` (point-to-point) |
| 2 | Compute `rank / out_degree` for owned vertices while the messages are in flight | none |
| 3 | Wait for all ghost ranks | `MPI_Waitall` |
| 4 | Compute ghost contributions, then `PR(v) = (1-d)/N + d·D/N + d·Σ PR(u)/out(u)` | none |
| 5 | Reduce `{L1 error, dangling mass of the new vector}` across ranks | one `MPI_Allreduce(SUM)` of 2 doubles |

- **Dangling mass.** `D`, the total rank on vertices with out-degree 0, comes
  from the previous iteration's reduction. It is spread equally over all N
  vertices, as in Phase 1.
- **Termination.** Every rank receives the same reduced error. All ranks
  therefore stop at the same iteration (`error < tol`) or at `max_iter`.
- **Result.** In both cases the newest vector is returned, as in Phase 1.

**After the loop:**
- `MPI_Allreduce(MAX)` for the timings.
- `MPI_Allreduce(SUM)` for `rank_sum`.
- `MPI_Gatherv` to collect the full vector on rank 0.

Edge cases handled:
- dangling vertices, and graphs where every vertex is dangling
- isolated vertices, including ranks that own only isolated vertices
- self-loops
- duplicate edges
- N < P (ranks that own nothing)
- the empty graph (0 iterations, as in Phase 1)
- invalid parameters (`std::invalid_argument` is thrown on every rank)
- a partition built for a different communicator

## Build and run (Ubuntu/WSL, from the repository root)

```bash
sudo apt install -y openmpi-bin libopenmpi-dev       # once

# Build (the official Phase 2 build script; output: build/phase2/mpi_pagerank)
benchmarks/phase2/scaling/benchmark_mpi.sh

# Run the documented one-host command (localhost slots=8)
NP=4 GRAPH=tests/data/tiny_graph.txt scripts/phase2/run_mpi.sh --verify
# Or launch directly
mpirun -np 4 build/phase2/mpi_pagerank --graph tests/data/tiny_graph.txt \
    --damping 0.85 --tol 1e-6 --max-iter 100 --verify
#   optional: --output ranks.txt   (rank 0 writes "<vertex> <rank>" for every vertex)

# Correctness tests (P = 1 2 3 4 by default; pass other counts as arguments)
tests/phase2/mpi_pagerank/run_tests.sh
```

Use `mpirun --oversubscribe` when P is larger than the number of cores. The
test script adds the flag automatically when it is supported.

**Output.** Rank 0 prints these `key=value` lines:
- `processes`, `nodes`, `edges`
- `iterations`, `error`, `converged`, `rank_sum`
- `solver_seconds`, `load_seconds`, `partition_seconds`
- `communication_seconds`, `computation_seconds`
- `local_edges_min`, `local_edges_max`, `ghost_vertices_total`
- `peak_rss_kib`
- `max_abs_difference`, with `--verify` only

It then prints the ten highest-ranked vertices.

## Current distribution and known limitations

- **Root-side loading and distribution.** Only rank 0 reads the full graph.
  It constructs the contiguous destination ranges and sends each rank only its
  local incoming CSR arrays, ownership boundaries, and ghost metadata. Rank 0
  temporarily retains the full graph and all local partition payloads while
  distributing them; non-root ranks do not load the graph file.
- **Load balance.** Destination row boundaries are selected from cumulative
  incoming-edge counts. A row cannot be split, so a high-degree destination
  can still cause imbalance. `local_edges_min` and `local_edges_max` expose
  the observed range.
- **Cluster scope.** Current runs use one host. A hostfile enables reproducible
  local launches but does not constitute multi-node evidence.
- **Timings on a 4-core laptop under WSL.** With no MPI at all, four
  independent single-rank copies running together were each about 3.4× slower
  than one copy alone. On that machine, shared hardware limits the MPI speedup,
  not communication. Report the results as single-host multi-process scaling.
