# Distributed-Memory PageRank with MPI

## Phase 2 implementation and performance evaluation

**SW401 – Parallel and Distributed Data Processing**  
**Experimental host:** WSL2, Ubuntu 24.04 environment  
**Report date:** 12 December 2026

### Abstract

This report records both the historical Phase 2 MPI prototype and the updated edge-balanced implementation. Both preserve incoming-edge CSR, point-to-point ghost exchange and reductions for dangling mass and global convergence. The earlier equal-vertex implementation replicated graph loading and skipped P=8. The updated driver loads the graph on rank 0 only, sends each rank its contiguous edge-balanced destination rows, and completed three-run 100 MiB strong and nested weak scaling at P=1,2,4,8. Updated strong-scaling median solver time falls from 1.452 s at P=1 to 0.941 s at P=8; all ranks still share one WSL2 host. Weak-scaling efficiency drops to 10.9% at P=8. These are single-host process measurements, not multi-node scaling.

## 1. Introduction and objective

PageRank estimates the relative importance of vertices in a directed graph by repeatedly distributing rank along outgoing edges. Phase 1 provides Sequential and OpenMP solvers. Phase 2 adds MPI so graph work and rank vectors can be distributed across processes, then evaluates correctness, communication behavior, and scaling.

The goal of this study is to document the integrated design and assess measured performance without treating a single-host experiment as a cluster result. Comparisons use the same graph and PageRank parameters where applicable. Reported times are medians of three successful measured repetitions; ranges are the observed minimum and maximum. A one-run verification or warm-up is separate from those measured repetitions. The repository contains the team implementation guide, but no separate official course handout; the guide itself notes that the course brief remains authoritative.

## 2. Architecture and graph partitioning

The Phase 1 graph stores incoming-edge CSR. For an edge `u → v`, global source ID `u` appears in the incoming row for destination `v`. The original partitioner assigned equal vertex-count contiguous half-open ranges. The current driver sets contiguous boundaries at cumulative incoming-edge targets, keeping destination CSR rows intact while making edge work substantially more even. Rank 0 loads the source graph and sends each process only its local CSR rows, out-degrees, ownership boundaries and ghost metadata. The root temporarily retains the whole graph and partition payloads during distribution. Source IDs remain global, and remote sources form a unique ghost list.

![MPI PageRank graph preparation and iteration data flow.](figures/phase2_dataflow.png)

**Figure 1.** Historical architecture figure for the replicated-loading prototype. The current root-load/send-local-partition implementation is described above. Both versions retain the same ghost exchange and reduction iteration structure.

For the strong-scaling and implementation-comparison experiments, the input was `data/samples/livejournal_100MB.txt`: 104,857,589 bytes, 4,847,571 vertices, and 8,015,157 directed edges. Its SHA-256 was `1aca90f4a37fcb450fd0280d86e846bd97ab3100c6a3faf72f333dc3fe9cf5cf`. The dataset is an edge-order prefix, not a random sample. In the historical prototype each rank loaded this entire file. In the current driver only rank 0 loads it before distributing partition payloads.

## 3. Distributed PageRank and communication

The solver retains the Phase 1 PageRank semantics. With damping factor `d`, global node count `N`, dangling rank mass `D`, and incoming sources `u`, the update is

`PR(v) = (1 − d)/N + dD/N + d Σ(PR(u)/out_degree(u))`.

Each iteration exchanges the previous rank values for required ghost vertices, computes local contributions, updates owned destination vertices, and reduces the global L1 convergence error and next dangling mass. All ranks use the same convergence decision. The solver uses `MPI_Irecv`/`MPI_Isend` and `MPI_Waitall` for ghost values; local contribution work is performed while requests are in flight. `MPI_Alltoall`/`MPI_Alltoallv` construct the ghost request plan, and `MPI_Allreduce` combines global quantities. The final full vector is gathered for verification/output when requested.

On the strong-scaling dataset, the verification runs for MPI P=1, 2, and 4 converged in 29 iterations. The maximum absolute difference against Sequential was respectively 0, 4.80×10⁻¹⁵, and 2.70×10⁻¹⁵, below the configured 1×10⁻⁶ comparison tolerance. Rank sums were within approximately 7×10⁻¹¹ of one. Weak-scaling verification also passed at P=1, 2, and 4 (52, 51, and 49 iterations); maximum differences were 0, 2.44×10⁻¹⁹, and 1.08×10⁻¹⁹.

### Communication microbenchmarks

The separate ping-pong experiment used two MPI ranks, warm-ups, and 1,000 measured samples per message size. Median effective bandwidth rose to 13.22 GB/s at 256 KiB, then measured 8.75 GB/s at 1 MiB. One-way latency is estimated as half the round-trip time and varied non-monotonically for small messages, so these figures characterize this benchmark environment rather than application-level PageRank throughput.

The repeated blocking/nonblocking comparison measured 16, 64, and 256 KiB payloads with 500 repetitions per mode. Median total times were 1.159/1.161 ms, 1.166/1.163 ms, and 1.188/1.186 ms (blocking/nonblocking). The differences are small and do not establish a consistent nonblocking advantage. The benchmark documentation identifies this communication experiment as having been run in a shared Codespaces environment; its absolute timings should not be conflated with the WSL2 scaling timings.

![MPI ping-pong round-trip time and effective bandwidth by message size.](../../results/phase2/communication/analysis_20261223/ping_pong_regions.png)

**Figure 2.** RTT and effective-bandwidth measurements with descriptive latency-sensitive (≤1 KiB), transition (4–16 KiB), and bandwidth-sensitive (≥16 KiB) regions. Median bandwidth reached 13.22 GB/s at 256 KiB and fell to 8.75 GB/s at 1 MiB. The P=4 one-update PageRank run reported a maximum ghost payload of 673,200 bytes; its two-value reduction payload is 16 bytes. Thus the measured application has both small latency-sensitive collective messages and halo messages between the 256 KiB and 1 MiB tested sizes.

Subtracting nonblocking residual wait medians from blocking communication medians estimates 1.20 µs (27.4%), 2.33 µs (26.2%), and 1.33 µs (4.6%) potentially hidden at 16, 64, and 256 KiB. These are approximate differences across distinct timing scopes, not an isolated direct measurement of overlap. The evidence CSV is `results/phase2/communication/analysis_20261223/overlap_hidden_estimate.csv`.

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

## 5. Historical strong scaling and Sequential/OpenMP comparison

The fixed 100 MiB problem produced the following historical solver medians. Sequential is the comparison baseline; MPI and OpenMP efficiencies use their own one-worker baselines. Figure 3 plots solver time across worker counts. The MPI P=8 row is explicitly skipped, not a zero-time result.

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

**Figure 3.** Historical strong-scaling solver time on the same 100 MiB LiveJournal prefix; P=8 MPI has no runtime result.

MPI P=4 was about 1.69 times faster than OpenMP with four threads in this historical experiment. Sequential-relative speedups are in the table, and Figure 4 plots MPI/OpenMP efficiency against each implementation’s own one-worker baseline. MPI P=4’s historical communication fraction was 64%, and its equal-vertex partition assigned 16,342 to 6,710,864 edges per rank. OpenMP improvement flattened between four and eight threads. Synchronization, bandwidth, communication and work distribution are plausible factors, but no profiler attributes the difference to one cause. MPI reached 39.2% efficiency at P=4; OpenMP reached 29.2% at eight threads.

Relative to each implementation’s own one-worker baseline, measured MPI speedups were 1.24× at P=2 and 1.57× at P=4. OpenMP speedups were 1.34×, 2.14×, and 2.34× at 2, 4, and 8 threads. Their efficiencies are these speedups divided by worker count, as shown in the table.

![Strong-scaling parallel efficiency for MPI and OpenMP.](../../plots/phase2/scaling/strong/20261212T104328Z/strong_efficiency.png)

**Figure 4.** MPI/OpenMP efficiency uses each implementation’s own one-worker baseline. Sequential-relative speedup is given in the table.

The RAM guard skipped MPI P=8 because the estimated replicated graph memory plus the required 1 GiB reserve exceeded available memory. The run was not attempted as a measured configuration. The Sequential and OpenMP P=8 runs were not MPI scaling configurations and were completed successfully.

### Updated edge-balanced MPI strong-scaling run

After changing graph distribution and ownership, a new 100 MiB experiment ran three verified repetitions at P=1,2,4,8. These results supersede the historical MPI rows for current code; historical raw files remain preserved. The code ran one host, d=.85, L1 tolerance 1e-6 and 29 iterations. The runner logs and summary are in `results/phase2/scaling/edgebalanced_100mb_20261223/`.

| MPI P | Median solver s | Min–max s | Speedup vs P=1 | Efficiency | Local edges min–max | Maximum rank difference from Sequential |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1.452 | 1.357–1.482 | 1.000 | 100.0% | 8,015,157–8,015,157 | 0 |
| 2 | 1.190 | 1.111–1.420 | 1.219 | 61.0% | 4,007,578–4,007,579 | 7.32e-17 |
| 4 | 1.093 | 0.906–1.193 | 1.328 | 33.2% | 2,003,634–2,003,944 | 2.57e-15 |
| 8 | 0.941 | 0.826–1.076 | 1.543 | 19.3% | 1,001,778–1,002,048 | 2.81e-15 |

The updated partitions nearly equalize incoming edge work. Speedup still falls well below ideal linear scaling because halo exchanges, global reductions and single-host resource contention become more important as local computation shrinks. The P=8 result is measured and completed; it is not a multi-node result.

## 6. Historical weak scaling and workload limitations

The deterministic generator selects the smallest vertex-ID prefix whose induced subgraph reaches approximately 2,000,000 edges per MPI process. A directed edge is retained only when both endpoints are inside the selected prefix. Edges crossing its boundary are filtered and counted; edges crossing MPI ownership boundaries within the selected graph remain present. These inputs are nested induced subgraphs, not independent random samples or disjoint shards. Figure 5 shows the historical weak-scaling solver times.

| MPI processes (input MiB) | Vertices | Edges | Edges/process | Nodes/process | Filtered boundary edges | Solver median (s) | Weak efficiency |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 (23.01) | 104,529 | 2,000,019 | 2,000,019 | 104,529 | 11,065,436 | 0.151 | 100% |
| 2 (48.56) | 183,344 | 4,000,032 | 2,000,016 | 91,672 | 15,605,444 | 0.161 | 93.7% |
| 4 (100.44) | 326,574 | 8,000,054 | 2,000,014 | 81,644 | 19,774,376 | 0.310 | 48.7% |
| 8 (204.86) | 598,871 | 16,000,172 | 2,000,022 | 74,859 | 23,013,766 | **Skipped: RAM guard** | — |

![Weak-scaling solver time.](../../plots/phase2/scaling/weak/20261212T105428Z/weak_runtime.png)

**Figure 5.** Historical weak-scaling solver median as input size grows; P=8 has no measured bar because execution was skipped by the RAM guard.

In the historical equal-vertex partition, weak efficiency drops to 48.7% at P=4 and the local edge range is 1,466,818–2,614,620 per rank. The P=8 workload existed but was not run because its estimated replicated memory exceeded available RAM. Those skipped rows are historical; the new edge-balanced P=8 results follow.

### Updated edge-balanced weak-scaling run

Three new verified repetitions completed at every P, including P=8, using the same manifest's nested induced subgraphs and 2,000,000-edge-per-process target. Exact raw output and summaries are under `results/phase2/scaling/weak_edgebalanced_20261223/`.

| P | Vertices | Edges | Median solver s | Min–max s | Weak efficiency | Max rank error |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 104,529 | 2,000,019 | 0.1610 | 0.1551–0.1691 | 100.0% | 0 |
| 2 | 183,344 | 4,000,032 | 0.1773 | 0.1685–0.1812 | 90.8% | 2.44e-19 |
| 4 | 326,574 | 8,000,054 | 0.4151 | 0.3086–0.8695 | 38.8% | 5.42e-20 |
| 8 | 598,871 | 16,000,172 | 1.4800 | 1.3929–2.0756 | 10.9% | 1.08e-19 |

The nearly fixed edge target does not produce constant runtime. The nested
prefixes change vertex counts and graph composition, and communication and
reduction costs rise; the large range at P=4 also shows run variability.

## 7. Communication overhead, load balance, and limitations

In the historical equal-vertex implementation, communication accounted for approximately 67% of MPI solver time at P=2 and 64% at P=4. In its weak run the fractions were 9.5% at P=2 and 34% at P=4. Those figures belong to the earlier partition design and should be interpreted alongside its severe edge imbalance. In the updated one-update P=4 run, the largest per-peer ghost message was 673,200 bytes and the fixed error/dangling reduction payload was 16 bytes.

Process wall medians were 4.96, 4.37, and 4.31 s for strong MPI P=1, 2, and 4, respectively, compared with solver medians of 1.35, 1.09, and 0.86 s. The difference reflects startup, loading, and partition construction in the wall boundary. For strong MPI, median loading was about 2.87, 2.54, and 2.49 s; partition time was about 0.155, 0.112, and 0.295 s. These costs make the end-to-end scaling gain smaller than the solver-only gain. Peak RSS is reported per run/rank rather than as aggregate node memory; across strong MPI measured configurations, maximum recorded RSS values ranged from about 218 to 244 MiB. Per-rank figures should not be mistaken for total memory consumed by all ranks.

The principal remaining limitations are: all scaling ranks share one WSL2 host; rank 0 retains the full graph and partition payloads during distribution; destination rows remain indivisible, so edge balance is approximate; the strong input is a prefix sample; and the weak datasets filter edges crossing their vertex-prefix boundary. Three-run medians are descriptive rather than a broad performance characterization. P=8 now has new measured runs; the older P=8 skipped rows remain only as historical results. Communication microbenchmarks were measured in a separate shared Codespaces environment, so their absolute times are not directly comparable with WSL2 scaling runs.

The run manifests contain `pending` status strings for configurations that have successful measured rows. Raw CSV rows, verification records, and generated summaries show those configurations completed successfully. This is a manifest bookkeeping inconsistency; the raw measurements were retained and used for plots and summaries. The manifests have not been silently edited.

## 8. Conclusion

The updated MPI implementation passed sequential-reference checks at P=1,2,4,8. On the 100 MiB fixed input its solver median decreased to 0.941 s at P=8, with efficiency falling to 19.3%. Edge-balanced partitioning removed the earlier multi-million-record range, but communication, reductions and single-host contention remain visible. In weak scaling, runtime rose to 1.480 s at P=8 despite a nearly constant edge target per process; the nested prefixes and communications prevent ideal weak scaling.

The study demonstrates single-host MPI execution and CSV-backed scaling results at P=1,2,4,8. It does not establish multi-node behavior or a generally optimal partitioning strategy. A future distributed-input or collective partition method may reduce root-side startup memory, and larger-memory multi-node runs would test whether results transfer beyond this host. The Phase 2 demonstration preparation is a recording aid, not a claim that a video has been recorded.

