# Distributed-Memory PageRank with MPI

## Phase 2 implementation and performance evaluation

**SW401 – Parallel and Distributed Data Processing**  
**Experimental host:** WSL2, Ubuntu 24.04 environment  
**Report date:** 12 December 2026

### Abstract

This report evaluates the Phase 2 distributed-memory PageRank implementation on the SNAP LiveJournal directed graph. The implementation preserves the project’s incoming-edge CSR representation, partitions destination vertices into contiguous ownership ranges, exchanges remote source ranks with MPI point-to-point operations, and uses reductions for dangling mass and global convergence. Correctness is checked against the Phase 1 Sequential implementation. On a fixed 100 MiB prefix dataset, MPI P=4 achieved a median solver time of 0.860 s, compared with 1.450 s for OpenMP with four threads and 2.741 s for Sequential. Strong-scaling MPI P=8 and weak-scaling P=8 were skipped by the runner’s RAM guard. The weak-scaling workloads are deterministic nested vertex-prefix induced subgraphs; they are not independent graph partitions. All MPI measurements described here ran on one WSL2 host and therefore measure single-host process scaling, not multi-node scaling.

## 1. Introduction and objective

PageRank estimates the relative importance of vertices in a directed graph by repeatedly distributing rank along outgoing edges. Phase 1 provides Sequential and OpenMP solvers. Phase 2 adds MPI so graph work and rank vectors can be distributed across processes, then evaluates correctness, communication behavior, and scaling.

The goal of this study is to document the integrated design and assess measured performance without treating a single-host experiment as a cluster result. Comparisons use the same graph and PageRank parameters where applicable. Reported times are medians of three successful measured repetitions; ranges are the observed minimum and maximum. A one-run verification or warm-up is separate from those measured repetitions. The repository contains the team implementation guide, but no separate official course handout; the guide itself notes that the course brief remains authoritative.

## 2. Architecture and graph partitioning

The Phase 1 graph stores incoming-edge CSR. For an edge `u → v`, global source ID `u` appears in the incoming row for destination `v`. The partitioner assigns each destination vertex to exactly one rank using deterministic contiguous half-open ranges. It divides the global vertex count as evenly as possible, giving the first remainder ranks one extra vertex. A rank’s local CSR contains only its owned destination rows, while the source IDs remain global. Out-degrees for local vertices and unique remote source (“ghost”) vertices are retained for PageRank updates.

![MPI PageRank graph preparation and iteration data flow.](figures/phase2_dataflow.png)

**Figure 1.** The input is loaded independently on each rank, then reduced to that rank’s contiguous destination range and incoming CSR rows. A one-time collective constructs the ghost request plan. Each iteration exchanges previous rank values with dependent peers, performs independent owned-source contribution work before `MPI_Waitall`, updates local rows, and reduces global error and dangling mass. The loop continues until convergence or the iteration limit; final local rank blocks are gathered for rank-0 output. The scheduled computation exposes an overlap opportunity but does not prove the communication is fully hidden.

For the strong-scaling and implementation-comparison experiments, the input was `data/samples/livejournal_100MB.txt`: 104,857,589 bytes, 4,847,571 vertices, and 8,015,157 directed edges. Its SHA-256 was `1aca90f4a37fcb450fd0280d86e846bd97ab3100c6a3faf72f333dc3fe9cf5cf`. The dataset is a prefix sample, not a random sample. Each MPI rank currently loads the complete input graph before building its local partition. This replicates graph-loading memory across ranks and is the reason the scaling runner’s resource guard matters.

## 3. Distributed PageRank and communication

The solver retains the Phase 1 PageRank semantics. With damping factor `d`, global node count `N`, dangling rank mass `D`, and incoming sources `u`, the update is

`PR(v) = (1 − d)/N + dD/N + d Σ(PR(u)/out_degree(u))`.

Each iteration exchanges the previous rank values for required ghost vertices, computes local contributions, updates owned destination vertices, and reduces the global L1 convergence error and next dangling mass. All ranks use the same convergence decision. The solver uses `MPI_Irecv`/`MPI_Isend` and `MPI_Waitall` for ghost values; local contribution work is performed while requests are in flight. `MPI_Alltoall`/`MPI_Alltoallv` construct the ghost request plan, and `MPI_Allreduce` combines global quantities. The final full vector is gathered for verification/output when requested.

On the strong-scaling dataset, the verification runs for MPI P=1, 2, and 4 converged in 29 iterations. The maximum absolute difference against Sequential was respectively 0, 4.80×10⁻¹⁵, and 2.70×10⁻¹⁵, below the configured 1×10⁻⁶ comparison tolerance. Rank sums were within approximately 7×10⁻¹¹ of one. Weak-scaling verification also passed at P=1, 2, and 4 (52, 51, and 49 iterations); maximum differences were 0, 2.44×10⁻¹⁹, and 1.08×10⁻¹⁹.

### Communication microbenchmarks

The separate ping-pong experiment used two MPI ranks, warm-ups, and 1,000 measured samples per message size. Median effective bandwidth rose to 13.22 GB/s at 256 KiB, then measured 8.75 GB/s at 1 MiB. One-way latency is estimated as half the round-trip time and varied non-monotonically for small messages, so these figures characterize this benchmark environment rather than application-level PageRank throughput.

The repeated blocking/nonblocking comparison measured 16, 64, and 256 KiB payloads with 500 repetitions per mode. Median total times were 1.159/1.161 ms, 1.166/1.163 ms, and 1.188/1.186 ms (blocking/nonblocking). The differences are small and do not establish a consistent nonblocking advantage. The benchmark documentation identifies this communication experiment as having been run in a shared Codespaces environment; its absolute timings should not be conflated with the WSL2 scaling timings.

## 4. Experimental environment and methodology

Scaling was run on one WSL2 host (`DESKTOP-R8BPFAM`) with a 12th-generation Intel Core i5-12450H (6 physical cores, 12 logical processors), g++ 13.3.0, C++17, and Open MPI 4.1.6. The scaling build used `-O3`; MPI ranks were bound to cores. Available memory at run start was approximately 2.35 GiB for strong scaling and 2.36 GiB for weak scaling. The common PageRank settings were damping 0.85, L1 tolerance 1×10⁻⁶, maximum 100 iterations, and comparison tolerance 1×10⁻⁶. Each configuration used one warm-up or verification run and three measured repetitions where the resource guard allowed it.

The main performance metric is **solver time**, which times the iteration loop. **Process wall time** is reported separately and includes launcher/startup and graph loading; MPI process wall time also includes partitioning. The OpenMP harness performs an internal Sequential reference computation, so its process-wall timing is not directly comparable with the MPI process-wall boundary. Solver times are the more suitable implementation comparison. Runnable configurations used one warm-up or verification run and three measured repetitions; configurations skipped by the RAM guard were not run. Strong scaling speedup is `T(1)/T(p)` against the same implementation’s one-worker solver time; parallel efficiency is speedup divided by worker count. Sequential-relative speedup uses Sequential’s one-thread result. Weak efficiency is `T(P=1)/T(P)` as the input grows.

| Setting | Value |
|---|---|
| Host / placement | Single WSL2 host; all MPI ranks share one machine |
| CPU | Intel Core i5-12450H; 6 physical / 12 logical cores |
| Compiler / flags | g++ 13.3.0; C++17, `-O3` |
| MPI | Open MPI 4.1.6 |
| PageRank parameters | d=0.85; L1 tolerance=1×10⁻⁶; max=100 iterations |
| Repetitions | One warm-up/verification; three measured runs per runnable configuration |
| Scaling input | 100 MiB prefix for strong and Sequential/OpenMP comparison |

## 5. Strong scaling and Sequential/OpenMP comparison

The fixed 100 MiB problem produced the following solver medians. Sequential is the comparison baseline; MPI and OpenMP efficiencies use their own one-worker baselines. Figure 2 plots solver time across worker counts. The MPI P=8 row is explicitly skipped, not a zero-time result.

| Implementation | Workers | Median solver (s) | Min–max (s) | Speedup vs Sequential | Own-baseline efficiency |
|---|---:|---:|---:|---:|---:|
| Sequential | 1 thread | 2.741 | 2.482–3.926 | 1.00× | — |
| OpenMP | 1 thread | 3.109 | 2.613–3.692 | 0.88× | 100% |
| OpenMP | 2 threads | 2.327 | 2.082–2.507 | 1.18× | 66.8% |
| OpenMP | 4 threads | 1.450 | 1.374–1.633 | 1.89× | 53.6% |
| OpenMP | 8 threads | 1.330 | 1.111–1.439 | 2.06× | 29.2% |
| MPI | 1 process | 1.349 | 1.326–1.564 | 2.03× | 100% |
| MPI | 2 processes | 1.085 | 1.059–1.325 | 2.53× | 62.2% |
| MPI | 4 processes | 0.860 | 0.850–0.945 | 3.19× | 39.2% |
| MPI | 8 processes | **Skipped: RAM guard** | — | — | — |

![Strong-scaling solver runtime on the fixed input.](../../plots/phase2/scaling/strong/20261212T104328Z/strong_runtime.png)

**Figure 2.** Strong-scaling solver time on the same 100 MiB LiveJournal prefix; bars/markers represent measured configurations only, and P=8 MPI has no runtime result.

MPI P=4 was about 1.69 times faster than OpenMP with four threads in this experiment. Sequential-relative speedups are in the table, and Figure 3 plots MPI/OpenMP efficiency against each implementation’s own one-worker baseline. The data do not isolate a single cause. MPI P=4’s reported communication fraction was 64%, and the range of incoming edges assigned to a rank was 16,342 to 6,710,864. Figures 4 and 5 show the communication breakdown and partition edge range. OpenMP’s solver-time improvement also flattened between four and eight threads. Synchronization, memory bandwidth, rank communication, and work distribution are plausible factors, but no profiler experiment here attributes the observed difference to one of them. Efficiency falls with worker count for both methods: MPI reaches 39.2% at P=4, while OpenMP reaches 29.2% at eight threads. Communication and imbalance are directly visible in the MPI measurements; the experiments do not separately quantify all hardware and runtime effects.

Relative to each implementation’s own one-worker baseline, measured MPI speedups were 1.24× at P=2 and 1.57× at P=4. OpenMP speedups were 1.34×, 2.14×, and 2.34× at 2, 4, and 8 threads. Their efficiencies are these speedups divided by worker count, as shown in the table.

![Strong-scaling parallel efficiency for MPI and OpenMP.](../../plots/phase2/scaling/strong/20261212T104328Z/strong_efficiency.png)

**Figure 3.** MPI/OpenMP efficiency uses each implementation’s own one-worker baseline. Sequential-relative speedup is given in the table.

![Strong MPI communication and computation time breakdown.](../../plots/phase2/scaling/strong/20261212T104328Z/strong_mpi_breakdown.png)

**Figure 4.** Reported MPI computation and communication time by process count; P=8 is skipped by the RAM guard.

![Strong-scaling MPI partition edge balance.](../../plots/phase2/scaling/strong/20261212T104328Z/strong_mpi_partition_edge_balance.png)

**Figure 5.** Minimum and maximum local incoming-edge counts per rank. P=8 is marked as skipped; no zero-valued measurement is implied.

The RAM guard skipped MPI P=8 because the estimated replicated graph memory plus the required 1 GiB reserve exceeded available memory. The run was not attempted as a measured configuration. The Sequential and OpenMP P=8 runs were not MPI scaling configurations and were completed successfully.

## 6. Weak scaling and workload limitations

The deterministic generator selects the smallest vertex-ID prefix whose induced subgraph reaches approximately 2,000,000 edges per MPI process. A directed edge is retained only when both endpoints are inside the selected prefix. Edges crossing its boundary are filtered and counted; edges crossing MPI ownership boundaries within the selected graph remain present. These inputs are nested induced subgraphs, not independent random samples or disjoint shards. Figure 6 shows the measured weak-scaling solver times.

| MPI processes (input MiB) | Vertices | Edges | Edges/process | Nodes/process | Filtered boundary edges | Solver median (s) | Weak efficiency |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (23.01) | 104,529 | 2,000,019 | 2,000,019 | 104,529 | 11,065,436 | 0.151 | 100% |
| 2 (48.56) | 183,344 | 4,000,032 | 2,000,016 | 91,672 | 15,605,444 | 0.161 | 93.7% |
| 4 (100.44) | 326,574 | 8,000,054 | 2,000,014 | 81,644 | 19,774,376 | 0.310 | 48.7% |
| 8 (204.86) | 598,871 | 16,000,172 | 2,000,022 | 74,859 | 23,013,766 | **Skipped: RAM guard** | — |

![Weak-scaling solver time.](../../plots/phase2/scaling/weak/20261212T105428Z/weak_runtime.png)

**Figure 6.** Weak-scaling solver median as input size grows; P=8 has no measured bar because execution was skipped by the RAM guard.

Edges per process stay within about 0.002% of target. However, vertices per process fall by about 28% from P=1 to P=8 because low-ID prefixes are denser. Thus this workload holds edge work approximately constant, not every source of per-vertex work. Weak efficiency drops to 48.7% at P=4; communication accounts for 34% of solver time at that point, while the measured local edge range is 1,466,818–2,614,620 per rank. Figure 7 visualizes the per-rank edge-count range. The P=8 workload is present as a deterministic dataset, but execution was skipped: estimated memory was about 4 GiB before the 1 GiB reserve, greater than available memory. It contributes no runtime measurement.

![Weak-scaling MPI partition edge balance.](../../plots/phase2/scaling/weak/20261212T105428Z/weak_mpi_partition_edge_balance.png)

**Figure 7.** Minimum and maximum local incoming-edge count per rank for measured weak-scaling runs; P=8 is skipped and has no plotted result.

## 7. Communication overhead, load balance, and limitations

In strong scaling, communication accounted for approximately 67% of MPI solver time at P=2 and 64% at P=4. In weak scaling the measured fractions were 9.5% at P=2 and 34% at P=4. These fractions are the solver’s recorded MPI communication time divided by solver time; they should be interpreted alongside the significant edge imbalance in the contiguous partition. The per-process edge counts show why equal vertex ownership does not guarantee equal iteration work on this graph.

Process wall medians were 4.96, 4.37, and 4.31 s for strong MPI P=1, 2, and 4, respectively, compared with solver medians of 1.35, 1.09, and 0.86 s. The difference reflects startup, loading, and partition construction in the wall boundary. For strong MPI, median loading was about 2.87, 2.54, and 2.49 s; partition time was about 0.155, 0.112, and 0.295 s. These costs make the end-to-end scaling gain smaller than the solver-only gain. Peak RSS is reported per run/rank rather than as aggregate node memory; across strong MPI measured configurations, maximum recorded RSS values ranged from about 218 to 244 MiB. Per-rank figures should not be mistaken for total memory consumed by all ranks.

The principal experimental limitations are: all scaling ranks share one WSL2 host; graph loading is replicated; the partition is contiguous and edge-imbalanced; the strong input is a prefix sample; the weak datasets filter edges crossing their vertex-prefix boundary; and P=8 scaling measurements are unavailable because of memory limits. The small, three-repetition sample makes the medians descriptive rather than a broad performance characterization. The communication microbenchmarks were measured in a separate shared Codespaces environment, so their absolute times are not directly comparable with the scaling runs.

The run manifests contain `pending` status strings for configurations that have successful measured rows. Raw CSV rows, verification records, and generated summaries show those configurations completed successfully. This is a manifest bookkeeping inconsistency; the raw measurements were retained and used for plots and summaries. The manifests have not been silently edited.

## 8. Conclusion

The MPI implementation passed its recorded Sequential-reference checks for the measured P=1, 2, and 4 configurations. On the fixed 100 MiB input, MPI P=4 produced the lowest measured solver median among the compared four-worker configurations, but communication time and a roughly 410× P=4 edge-count range reveal substantial costs and imbalance. OpenMP improved through eight threads, with declining efficiency and smaller gains at higher thread counts. Weak-scaling runtime increased notably at P=4 despite a nearly constant edge target per process; communication, remaining imbalance, and the workload’s decreasing vertices per process all matter when interpreting that result.

The study demonstrates single-host MPI execution and reproducible, CSV-backed scaling results at supported process counts. It does not establish multi-node behavior, P=8 performance, or a generally optimal partitioning strategy. Distributed graph loading, edge-balanced ownership, larger-memory multi-node runs, and profiling to separate runtime and memory-system effects are appropriate next steps. Figure 1 summarizes the implemented architecture and iteration data flow; the accompanying demonstration preparation is a recording aid and is not a claim that a video has been recorded.

