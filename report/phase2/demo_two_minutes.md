# Two-minute Phase 2 demonstration guide

This is a recording plan, not a recording. The MPI run below was successfully
executed with four ranks on the project's tiny graph. Timings are illustrative
of that run and will vary between executions.

## Prepare before recording

- Open `report/phase2/figures/phase2_dataflow.png` and the strong-scaling plot
  `plots/phase2/scaling/strong/20261212T104328Z/comparison_vs_sequential.png`.
- Have the prebuilt `build/phase2/mpi_pagerank` executable available. Do not
  compile the full benchmark suite or run the LiveJournal scaling workload on
  camera; either would take longer than the demonstration.
- Use a terminal in the repository root. The small command below has already
  succeeded with this environment's Open MPI runtime.

## Demonstration commands, in order

```bash
cd ~/SW401_Project
find src/mpi/partitioning src/mpi/pagerank -maxdepth 1 -type f -print | sort
test -x build/phase2/mpi_pagerank && ls -lh build/phase2/mpi_pagerank
mpirun --oversubscribe -np 4 build/phase2/mpi_pagerank \
  --graph tests/data/tiny_graph.txt --damping 0.85 --tol 1e-10 \
  --max-iter 300 --verify
sed -n '1,18p' results/phase2/scaling/strong/20261212T104328Z/summary.md
```

The second command confirms the existing MPI build rather than spending the
recording compiling it. If a fresh build is needed before recording, run
`benchmarks/phase2/scaling/benchmark_mpi.sh` beforehand, not during the
two-minute demonstration.

### Expected output cues

The file listing shows the partitioner and MPI solver/driver. The executable
check prints the existing binary's file details. The tiny-graph run has
previously reported:

```text
processes=4
nodes=6
edges=8
iterations=108
converged=true
rank_sum=1
max_abs_difference=0
top_ranked_nodes:
4: 0.261771895594
2: 0.247728230709
0: 0.144550282434
3: 0.144550282434
1: 0.100699654414
5: 0.100699654414
```

The run also prints `error`, solver/load/partition/communication/computation
times, edge counts, ghost count, and peak RSS; those timing and memory values
are run-specific. `max_abs_difference=0` is the direct Sequential-reference
check on this small graph. The summary command shows the measured strong-scaling
results and the explicitly skipped P=8 row.

## Timed speaking script (about 2 minutes)

**0:00–0:15 — Set the context**

“This is our SW401 Phase 2 PageRank project. The MPI experiments were run on
one WSL2 host, so these results show single-host process scaling, not
communication across physical compute nodes.”

**0:15–0:38 — Show the architecture figure**

“The input is loaded by each rank, then each rank builds its contiguous range
of destination rows from incoming-edge CSR. Source IDs remain global. Remote
sources needed by those rows are stored as unique ghosts, with their owner and
out-degree. The one-time collectives build the request plan.”

**0:38–0:52 — Show the project and prebuilt executable**

“Here are the partitioning and MPI solver files, and this is the executable
built with the project’s existing MPI benchmark build.”

**0:52–1:18 — Run the small correctness demonstration**

“I’m running the six-vertex test graph on four ranks with the same damping
factor across ranks, a tight tolerance, and the Sequential verification
enabled. It converges in 108 iterations, the rank sum is one, and the maximum
rank difference from Sequential is zero for this graph.”

**1:18–1:38 — Explain the iteration flow**

“Each iteration posts nonblocking receives and sends for ghost rank values.
The code schedules independent local source work before `MPI_Waitall`, then
updates local rows and uses an all-reduce for global convergence error and
dangling mass. This is an opportunity for overlap; it does not demonstrate
that communication is completely hidden.”

**1:38–2:00 — Show the measured comparison plot**

“On the same 100 MiB input, the measured four-process MPI solver median was
0.860 seconds, compared with 1.450 seconds for four-thread OpenMP and 2.741
seconds for Sequential. These are results from this run setup, not a general
claim. P=8 was skipped because the estimated replicated graph memory plus the
required 1 GiB reserve exceeded available RAM. No P=8 time is reported.”

## What should be visible

1. Terminal at the repository root, with the project file listing and binary
   check visible.
2. The four-rank tiny-graph output, especially `converged=true`, `rank_sum=1`,
   and `max_abs_difference=0`.
3. The architecture/data-flow figure while describing ownership, ghosts,
   exchanges, reductions, and rank-0 gather.
4. The strong-scaling comparison plot, with its dataset and baseline labels.

Keep the recording to these short views. Do not open or imply a multi-node
environment, and do not claim that this guide is a completed video.
