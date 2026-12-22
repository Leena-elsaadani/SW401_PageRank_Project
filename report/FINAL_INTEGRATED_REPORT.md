# PageRank on the LiveJournal Graph

**SW401 – Parallel and Distributed Data Processing**
**Integrated technical project report**
**Team:** Leena, Maya, Dareen, and Youssef (names verified in repository commit history; confirm preferred full names and ordering before submission)
**Submission date:** To be confirmed

**Official brief status:** UNVERIFIED. The uploaded course-description PDF could not be visually inspected with the available tools; no requirements are attributed to it here. Requirements in this report are taken from readable repository documentation and evidence.

## Abstract

This project follows PageRank from a sequential baseline through OpenMP, MPI, and Hadoop Streaming on the SNAP LiveJournal directed graph. The available manifest describes 4,847,571 logical vertices and 68,993,773 directed edge records in the cleaned full graph. Native implementations use incoming-edge CSR and redistribute dangling rank globally. Experiments include repeated 100 MiB and 500 MiB OpenMP measurements, single-host MPI strong and nested-induced-subgraph weak scaling, communication microbenchmarks, and one-update cross-model comparisons using Hadoop LocalJobRunner. The project also implements a loopback TCP PageRank query service and a top-k PageRank Streaming job. Current regression evidence records 3/3 TCP tests, 2/2 original Hadoop PageRank LocalJobRunner tests, and 4/4 top-k tests. Measurements show useful native scaling in some configurations, but MPI balance and memory constrain process counts; Hadoop setup and shuffle dominate the measured small-input workloads. Historical HDFS/YARN work includes failed or incomplete full-graph attempts, and no successful full-graph distributed Hadoop run or full-graph recovery is established. The original official brief PDF was not reliably previewed, so formal course-brief compliance remains unverified.

## Contents

1. Introduction and objectives · 2. Dataset and preprocessing · 3. PageRank methodology · 4. Phase 1: Sequential/OpenMP · 5. Phase 2: MPI · 6. Phase 3: Hadoop Streaming · 7. Optional bonus features · 8. Integrated performance comparison · 9. Correctness and validation · 10. Challenges, limitations and lessons · 11. Conclusion and future work · References · Evidence appendix

> **Evidence note.** Unless explicitly labelled as newly rerun, measurements in this report are historical repository evidence from the paths cited. The latest lightweight tests were rerun during the preceding remediation and their complete terminal logs are under `evidence/verification/`. The full dataset validator was not rerun. The authoritative Fall 2025 course brief is `SW 401 – Course Project Description.pdf`; the separate compliance audit maps the report to it.

## 1. Introduction and objectives

PageRank assigns a score to each vertex in a directed graph by repeatedly distributing rank along outgoing edges. The work is demanding at LiveJournal scale because every iteration traverses tens of millions of edges, reads and writes several million rank values, and must aggregate the rank of dangling vertices. Parallel implementations add synchronization and communication costs; Hadoop adds job startup, shuffle, storage and materialization costs.

The project implements a common PageRank workload in four forms: a C++ sequential baseline, an OpenMP shared-memory version, an MPI version with distributed destination ownership, and a C++ Hadoop Streaming pipeline. The two optional extensions expose precomputed PageRank values through TCP and select top-k vertices through a second Streaming analysis. The work evaluates numerical agreement, thread/process scaling, communication behavior, memory-related microbenchmarks, local Hadoop execution, HDFS replication and unsuccessful full-graph failure attempts. The core question is how these execution models change runtime, resource use and failure behavior as graph work is partitioned and moved.

The intended progression is to establish a serial reference, parallelize destination updates within a shared address space, distribute ownership across MPI ranks, and express iterative updates as independent MapReduce jobs. Each transition adds a different overhead: OpenMP reductions and scheduling, MPI halo communication and replicated startup memory, or Hadoop job launch, shuffle and materialized state. The project contains real measurements for these effects, but not all requested scales or deployment modes were available.

## 2. Dataset and preprocessing

The graph is SNAP `soc-LiveJournal1`, a directed social network. The project convention represents vertices as dense IDs from zero through the largest observed endpoint, so `N = max_id + 1 = 4,847,571`. An edge list cannot reveal any trailing isolates with IDs above the maximum endpoint; this limitation is documented in `data/phase3/README.md`.

| Input | Bytes | Logical vertices | Directed edge records | Construction |
|---|---:|---:|---:|---|
| 100 MiB target | 104,857,589 | 4,847,571 | 8,015,157 | Cleaned-file prefix |
| 500 MiB target | 524,287,992 | 4,847,571 | 37,672,977 | Cleaned-file prefix |
| Clean full graph | 1,011,604,076 | 4,847,571 | 68,993,773 | Full cleaned file |

These values and SHA-256 digests are recorded in `data/phase3/manifests/dataset_manifest.csv`. They are **historical manifest values**, not newly recomputed in the latest verification. The earlier data guide reports zero invalid input records. The current preprocessing contract skips blank lines and full-line `#` comments and accepts exactly two canonical, nonnegative ASCII decimal IDs; duplicates, direction and self-loops are retained. Invalid rows raise a path-and-line error. Clean output is written to a temporary file and atomically replaces the prior output only after validation.

The preprocessing summary counter is incremented after each successfully parsed and written record. A focused regression test confirms comments and blank lines are excluded, duplicates/self-loops are counted as records, and the printed count matches the output. The focused test command passed 5 tests; `bash tests/run_tests.sh` also passed. This source fix does not alter historical data or benchmark results. The full 1 GB data validation scan was not rerun; manifest values remain historical. The repository source preserves direction and duplicate records rather than simplifying the graph as an undirected/deduplicated graph.

## 3. PageRank methodology

For each directed edge `u → v`, source `u` contributes its current rank divided by its out-degree. Let `d` be damping, `N` the logical vertex count, and `D_t` the total rank held by vertices with out-degree zero. The update used in the code is:

$$
PR_{t+1}(v) = \frac{1-d}{N} + \frac{dD_t}{N} + d\sum_{u\to v}\frac{PR_t(u)}{outdegree(u)}
$$

The implementations initialize uniformly (`PR_0(v)=1/N`) and use `d=0.85` in the project comparisons. Duplicate edge records count as separate edges; self-loops are ordinary directed edges. Dangling rank is redistributed uniformly to every logical vertex. Iterative native runs use global L1 change and stop when it falls below tolerance or the maximum iteration count is reached. Phase 2 uses tolerance `1e-6`, maximum 100 iterations in the recorded scaling experiments. Hadoop’s driver computes global dangling mass and L1 difference between jobs; its default is one job/iteration, with a configured cap and stop threshold `1e-8`. The Phase 3 size comparison intentionally measures a single update from uniform ranks, not a converged PageRank run.

## 4. Phase 1 — Sequential and OpenMP

### 4.1 Implementation

`src/sequential/graph.cpp` constructs incoming-edge CSR: each destination row contains its incoming source IDs, while an out-degree array is counted from original source IDs. This supports a pull update, where each destination is independently computed from the prior rank vector. Sequential sums dangling mass, computes the update, measures L1 change and swaps buffers. The OpenMP version parallelizes dangling-rank and error sums with reductions and computes separate destination entries in parallel. Since workers read `previous` and write unique `current[v]` entries, the main rank update avoids edge-level write races. The implementation uses the shared graph loader.

### 4.2 Performance

The historical 100 MiB and 500 MiB experiment folders contain raw repeated runs, environment metadata, summaries, per-run logs and plots. Phase 1 report `report/performance_evaluation.md` documents five measured repetitions per configuration for 100 MiB and three for 500 MiB, with `d=.85`, L1 tolerance `1e-6`, max 100, one warm-up and OpenMP thread counts 1/2/4/8. Those timings are solver-only and exclude graph loading. The 100 and 500 MiB inputs are ordered prefixes, not random graph samples. Performance varies by run; the report includes ranges and coefficients of variation. The historical setup used WSL2 on an Intel Core i5-1135G7 host with four physical and eight logical cores and g++ 13.3.0.

The separate strong-scaling CSV provides a three-run median comparison on the 100 MiB prefix after 29 iterations: Sequential 2.741 s; OpenMP 1/2/4/8 threads 3.109/2.327/1.450/1.330 s. Relative to OpenMP’s one-thread result, speedup at 8 threads is 2.338 and efficiency is 29.2%. This scaling environment is WSL2 and should not be conflated with the separate Phase 1 performance runs on another host.

The separate repeated Phase 1 tables are useful for showing the non-monotonic behavior at smaller input size. On the 100 MiB run, sequential time was 2.885 s and OpenMP medians for 1/2/4/8 threads were 3.150/3.445/2.840/3.107 s. On 500 MiB, sequential was 16.499 s and OpenMP medians were 18.589/18.833/14.392/12.022 s. Relative to the one-thread OpenMP baselines, 4-thread 100 MiB speedup was 1.109 (25.4% efficiency), while 8-thread 500 MiB speedup was 1.546 (17.2% efficiency). The 100 MiB experiment therefore does not show a consistent gain at all thread counts; the larger workload amortizes more of the parallel overhead. These Phase 1 medians use their own run protocol and host metadata and are not substituted for the separate three-run strong-scaling table.

### 4.3 Memory and locality

`results/memory/` and `plots/memory/` contain three-trial standalone CSR locality, false-sharing and synchronization experiments. Shuffled traversal was 4.48×, 3.44× and 5.50× slower than ordered traversal for 100 MiB, 500 MiB and full inputs respectively. The padded false-sharing layout had higher measured update throughput than packed counters at 1/2/4/8 threads. Barrier and reduction microbenchmark costs increased with thread count. These are isolated microbenchmarks, not direct PageRank speedups.

The full graph profile reports median wall time 39.56 s and peak RSS 377.72 MiB for its profiled operation. The profile metadata identifies `/usr/bin/time`; cache references, cache misses, cycles and instructions are blank. The repository explicitly says hardware `perf` counters were unavailable. Therefore these results support time/RSS and locality discussion, not measured cache-miss claims.

![CSR locality, false sharing and synchronization plots are stored in the memory plot directory.](../plots/memory/csr_locality.png)

**Figure 1.** Existing CSR locality plot. It accompanies the ordered-versus-shuffled traversal experiment; it does not report hardware cache counters.

![Repeated 500 MiB OpenMP runtime plot.](../plots/performance/20261116T203814Z/livejournal_500MB_runtime.png)

**Figure 2.** Historical Phase 1 runtime measurements for the 500 MiB prefix. The CSV and per-run outputs remain the numeric source; this chart is not a new benchmark.

## 5. Phase 2 — MPI distributed-memory implementation

### 5.1 Partitioning and communication

MPI divides destination vertices into contiguous half-open ranges. Each rank stores incoming CSR rows for its owned destinations, with source IDs retained globally. Remote source dependencies form a unique ghost list with owner and out-degree metadata. A setup exchange builds request plans using collectives; each iteration posts `MPI_Irecv`/`MPI_Isend`, computes local contributions that do not require ghost values, calls `MPI_Waitall`, completes updates, and uses `MPI_Allreduce` for global error and dangling mass. Each process loads the full graph before extracting its local partition, so graph-loading memory is replicated across ranks.

![Existing MPI data-flow diagram.](phase2/figures/phase2_dataflow.png)

**Figure 3.** MPI graph preparation and iteration data flow from `report/phase2/figures/phase2_dataflow.png`. It shows replicated loading, local partition extraction, ghost exchange and global reductions.

### 5.2 Strong scaling

The historical strong-scaling experiment uses the same 100 MiB prefix, three measured runs per runnable configuration, `d=.85`, tolerance `1e-6`, maximum 100 iterations, and 29 iterations to convergence. All measurements were on one WSL2 host (Intel Core i5-12450H, 6 physical/12 logical cores, g++ 13.3.0, Open MPI 4.1.6). These are single-host process measurements, not multi-node MPI results.

| Implementation | Workers | Median solver time (s) | Speedups | Efficiencies |
|---|---:|---:|---:|---:|
| Sequential | 1 | 2.74084 | — | — |
| OpenMP | 1 / 2 / 4 / 8 | 3.109 / 2.327 / 1.450 / 1.330 | 1.00 / 1.34 / 2.14 / 2.34 | 100 / 66.8 / 53.6 / 29.2% |
| MPI | 1 / 2 / 4 | 1.349 / 1.085 / 0.860 | 1.00 / 1.24 / 1.57 | 100 / 62.2 / 39.2% |
| MPI | 8 | Skipped | — | — |

The MPI P=8 configuration was explicitly skipped by the runner’s memory guard; it has no runtime value. At P=4, reported incoming-edge balance ranged from 16,342 to 6,710,864 edges across ranks and communication occupied about 64% of MPI solver time. This imbalance limits interpretation of the speedup.

![Strong-scaling runtime plot.](../plots/phase2/scaling/strong/20261212T104328Z/strong_runtime.png)

**Figure 4.** Strong-scaling solver medians. No MPI P=8 measurement is represented.

### 5.3 Weak scaling and communication experiments

Weak-scaling inputs are nested induced subgraphs over vertex-ID prefixes, retaining an edge only when both endpoints are in the prefix. They are not independent shards. Edges per process are approximately two million at P=1/2/4, but vertices per process and graph density change; the P=8 workload was generated but execution was skipped by the memory guard. Median solver times are 0.1512, 0.1614 and 0.3103 s at P=1/2/4, producing weak efficiency 100%, 93.7%, and 48.7%. The report records filtered boundary edges and notes the workload limitation.

The ping-pong benchmark records 1,000 samples per message size. Median effective bandwidth peaks at 13.22 GB/s for 256 KiB and is 8.75 GB/s at 1 MiB. One-way latency is estimated as half round-trip time and is noisy for small messages. A repeated blocking/nonblocking comparison has 500 samples per mode at 16, 64 and 256 KiB; medians are respectively 1.159/1.161 ms, 1.166/1.163 ms and 1.188/1.186 ms. The measurements do not show a consistent nonblocking runtime advantage. Communication microbenchmarks were collected in a shared Codespaces environment, distinct from the WSL2 scaling host.

![Weak-scaling runtime plot.](../plots/phase2/scaling/weak/20261212T105428Z/weak_runtime.png)

**Figure 5.** Weak-scaling solver medians for measured P=1/2/4 configurations; P=8 is skipped.

## 6. Phase 3 — Hadoop Streaming

### 6.1 Pipeline design

The C++ preparation utility writes one node-state row per ID from `0` to `N-1`, with initial uniform rank, out-degree and outgoing adjacency. The mapper emits a tagged structure record for each vertex and one contribution for every outgoing edge. The combiner preserves structure and sums contribution values, an associative operation. The reducer groups by destination, requires one structure record, sums incoming contributions and computes the next rank. It receives `N` and global dangling mass as command-line parameters.

Because a Hadoop reducer sees only its key partition, reducer-local dangling mass would be incorrect. The driver scans the complete prior state before each job, sums rank for all degree-zero vertices, and supplies the same global value to every reducer. It retrieves output parts and checks vertex coverage, rank sums, unchanged adjacency fingerprints, L1 change and optional first-iteration expected output. Jobs are repeated for iterative PageRank; each iteration is a separate Streaming job. The driver’s complete-state downloads/scans cost local memory, disk and transfer per iteration.

### 6.2 Correctness and LocalJobRunner results

Historical local comparison evidence (`results/phase3/runtime/`) records one update from uniform rank, `d=.85`, 4,847,571 logical vertices, Hadoop 3.4.2 LocalJobRunner, two reducers and combiner off. The recorded workstation used an Intel Core i7-12650H, GCC 15.3.1/C++17, MPICH 5.0.3, Temurin 17.0.9, four OpenMP threads and four local MPI processes; some validation jobs overlapped. The CSV reports all-vertex maximum absolute differences against Sequential of `2.37e-20`, `1.25e-18`, and `1.09e-17` for 100 MiB, 500 MiB and full inputs; rank sums are approximately one. These are historical results. In the current environment the repository-pinned Hadoop 3.4.2 LocalJobRunner and Java 17 were configured locally, and the existing two-test integration suite passed (fresh log in the evidence index).

| Input | Serial s | OpenMP 4 s | MPI 4 s | Hadoop s | Rank sum |
|---|---:|---:|---:|---:|---:|
| 100 MiB prefix | 0.108 | 0.089 | 0.028623 | 47.450664 | 0.99999999989743033 |
| 500 MiB prefix | 0.303 | 0.201 | 0.060676 | 160.377754 | 0.99999999993555238 |
| Full cleaned graph | 0.662 | 0.423 | 0.139459 | 276.619026 | 1.0000000000006474 |

The native times are solver timers; Hadoop includes JVM launch, job scheduling, streaming processes, shuffle and output writing. Conversion, input inspection, upload and result verification are excluded. These unlike timing boundaries and LocalJobRunner execution do not establish Hadoop distributed speedup. The table identifies measured one-update experiments, not multi-iteration convergence.

### 6.3 Combiner

On the seven-vertex fixture, one paired local run reduced reducer input from 16 to 13 records and shuffle bytes from 469 to 389 (80 bytes, 17.1%). The mapper emitted 16 records in both cases. This verifies reduced local shuffle for that fixture; the one pair (2.382 s off and 2.303 s on) is insufficient to claim a runtime improvement.

![Existing combiner counters screenshot.](phase3/screenshots/combiner.png)

**Figure 6.** Terminal capture of local fixture combiner counters. It supports record and shuffle counts, not a statistically established speed gain.

### 6.4 HDFS, YARN and failure evidence

Existing HDFS records and screenshots show 100 MiB, 500 MiB and full cleaned files uploaded under `/sw401/phase3/input/`; the UI snapshot shows configured replication 2 and 128 MiB block size. `results/phase3/hdfs/replication_experiment.csv` reports eight blocks changing average replication 2.0→3.0 with zero under-replicated blocks in both snapshots. A DataNode UI screenshot shows three nodes in service at capture time. These establish historical HDFS operations, not a successful distributed PageRank job.

The YARN screenshot shows three applications, two succeeded and one failed, and one lost node. The failure report identifies four full-graph attempts, all failed or incomplete. One latest failure had partial task counters and block-read failures. HDFS diagnostics record a degraded snapshot (one live DataNode, 32 under-replicated blocks, seven missing blocks) and later healthy recovery. A seven-vertex fixture passed after recovery. There is no successful full-graph job, full-graph post-failure correctness comparison, or complete re-replication time series. The project therefore demonstrates HDFS replication observations and a small post-recovery test, but not successful full-graph failure recovery.

![HDFS input directory and replication settings.](../results/phase3/hdfs/screenshots/directory.png)

**Figure 7.** Existing HDFS browser capture showing the three uploaded inputs, replication factor 2 and 128 MiB block size.

![YARN application state during the recorded failure work.](../results/phase3/failure/screenshots/hadoop.png)

**Figure 8.** Existing YARN UI capture showing mixed application outcomes and a lost node. It is not evidence of successful full-graph recovery.

![Local Hadoop job completion on the seven-vertex fixture.](phase3/screenshots/jobs.png)

**Figure 9.** LocalJobRunner terminal capture of completed fixture jobs and the seven output ranks. This is local fixture evidence, not a full-graph distributed run.

![Historical one-update runtime comparison and scope labels.](phase3/screenshots/runtime.png)

**Figure 10.** Historical three-size comparison. The report interprets Hadoop values as job wall time and native values as solver time, so the rows are descriptive rather than speedup ratios.

![Historical local correctness output.](phase3/screenshots/validation.png)

**Figure 11.** Terminal capture of the local pipeline test and three historical Hadoop-versus-Sequential error summaries.

### 6.5 Consistency, replication and MapReduce limits

The pipeline writes each iteration to a fresh output directory and reads a completed, immutable prior iteration. HDFS makes completed file data visible to readers after close (or `hflush`); this is not general concurrent-update consistency. The NameNode uses heartbeats and block reports to track DataNodes; a node with stale reports is treated as unavailable, and missing replicas can be copied from healthy replicas when capacity permits. Checksum-invalid blocks must be recovered from a healthy copy. This pipeline avoids concurrent updates by treating each completed iteration as immutable. Replication improves availability against node loss but adds storage and network traffic. The recorded 2-to-3 replication change increased average copies from 2 to 3 across eight blocks, with zero under-replicated blocks in both saved snapshots. This experiment is distinct from the later failure snapshot, which showed missing/under-replicated blocks and eventual recovery.

MapReduce retries and output-commit behavior can contain some task failures: the successful attempt’s committed output is selected rather than duplicated task output. This does not guarantee a whole job succeeds when input blocks become unavailable, a worker outage exceeds retry policy, or local scratch space is exhausted. Here the full-graph YARN jobs failed or became incomplete; only a seven-vertex fixture passed after cluster recovery. The evidence therefore records partial failure and HDFS recovery observations, not a correct full-graph result after worker failure. This is a partial-failure case: some components can fail while others continue, and a client may receive timeout or unknown-job status without knowing immediately whether work is progressing. A stronger end-to-end guarantee would require successful completion, verified committed output and a full-graph correctness check, with additional retry, storage and execution cost.

Two MapReduce limitations are directly relevant: each PageRank iteration launches a new job and materializes the full graph state, while edge contributions and structure pass through the shuffle; the driver also downloads/scans the complete state for dangling mass and convergence checks. These costs can dominate small runs and require significant temporary disk, memory and network capacity.

## 7. Optional bonus features

Both optional extensions are implemented and tested locally. They are described separately because they serve different paths: the TCP service provides an interactive query over one precomputed result, while the second Streaming job performs a batch ranking analysis. Neither establishes a distributed Hadoop cluster deployment.

### 7.1 TCP/RPC-style PageRank query service

`src/query/server.cpp` uses the existing graph loader and PageRank implementation: it loads the selected edge list and computes PageRank once when the process starts. It then listens on loopback, handles one request at a time, and accepts a newline-terminated `GET <vertex_id>` request. A successful request returns `OK <id> <rank>`; malformed commands and unavailable IDs produce an error response. The server limits request length and applies a five-second receive timeout. `scripts/phase2/query_client.py` supplies a client with a configurable response timeout. Computing and loading before accepting requests avoids repeated graph initialization for each query.

The loopback end-to-end suite passed 3/3 tests: a valid vertex query, malformed/unavailable IDs, and incomplete request handling. The user supplied a fresh terminal screenshot of the rerun, showing 3 tests passed in 12.484 seconds. Full earlier output is preserved at `evidence/bonus/query_tests.log`; build output is in `evidence/bonus/query_build.log`. The executable can be built with `bash scripts/phase2/build_query_service.sh`; consult `docs/bonus_features.md` for the exact graph, port and client command. The service is single-threaded and binds only to loopback, so it is a local demonstration rather than a remotely accessible or concurrent production service. The rank response uses the implementation’s standard string conversion and is not a high-precision serialization contract. A client timeout cannot distinguish a slow server from a crashed or unreachable server; it means only that a response was not observed before the deadline.

![User-provided terminal capture of the TCP query-service test rerun.](../evidence/bonus/screenshots/tcp_query_tests.png)

**Figure 12.** Loopback query-service test output: 3/3 tests passed. This fixture test does not benchmark full-dataset startup.

### 7.2 Top-k PageRank MapReduce analysis

The course brief’s second-analysis option does not mandate a particular statistic. The project selected top-k PageRank vertices because it extends the existing PageRank output and can be independently checked against a small expected fixture. `src/hadoop/topk_mapper.py` parses vertex-state rows and emits rank/vertex records; `src/hadoop/topk_reducer.py` resolves duplicate vertex rows by retaining the maximum rank and orders the final selection by descending rank, then ascending vertex ID for deterministic ties. `scripts/phase3/run_topk.sh` exposes the reproducible Streaming invocation.

The Hadoop 3.4.2 LocalJobRunner test executed both mapper and reducer on the fixture. Four tests passed (4/4); actual counters show 7 mapper outputs, 7 reducer inputs and 3 reducer outputs, and the output matches the expected top three. The user supplied a fresh terminal screenshot showing 4 tests passed in 4.395 seconds. The saved actual output is `evidence/bonus/hadoop_streaming/topk_localjobrunner_verified.tsv`; the command and counters are in `evidence/bonus/hadoop_streaming/topk_localjobrunner_verified.log`. The full integration test log is `evidence/bonus/hadoop_streaming/final_hadoop_topk_regression.log`. Cluster mode was not executed: a local Hadoop runtime/JAR set exists, but no Hadoop CLI or distributed cluster was available. This is a distinct analysis job, not another iteration of PageRank.

![User-provided terminal capture of the top-k integration suite.](../evidence/bonus/screenshots/topk_integration_tests.png)

**Figure 13.** Top-k suite rerun: 4/4 tests passed, with LocalJobRunner counters visible. This is local fixture evidence, not distributed-cluster execution.

The saved fixture result is:

```text
0    0.14285714285714285
1    0.14285714285714285
2    0.14285714285714285
Map output records = 7; Reduce input records = 7; Reduce output records = 3
```

The equal scores exercise the deterministic vertex-ID tie-break. The complete logs retain the actual LocalJobRunner task startup, mapper/reducer launch, counters and exit status; this short excerpt is only a readable summary.

![User-provided terminal capture of direct top-k LocalJobRunner output.](../evidence/bonus/screenshots/topk_localjobrunner_output.png)

**Figure 14.** Direct LocalJobRunner fixture run and top-three output. The screenshot shows 7 reducer inputs, 3 reducer outputs, and vertices 0–2 with equal rank; it does not indicate a full-graph cluster run.

## 8. Integrated performance comparison

The one-update table earlier in Phase 3 reports one observation per input, LocalJobRunner for Hadoop, and native solver timers versus Hadoop job wall time; it cannot establish a fair speedup. Phase 2 scaling instead measures convergence over a fixed prefix in three runs. Hadoop is slower on these inputs because launch, shuffle and materialization dominate. A larger graph and/or enough independent workers may amortize startup and use parallel disk/shuffle bandwidth, but no crossover was measured.

| Comparison | Input and work | Workers/configuration | Evidence and interpretation |
|---|---|---|---|
| Phase 1 repeated runs | 100 MiB and 500 MiB ordered prefixes; converged PageRank | Sequential; OpenMP 1/2/4/8; 5 and 3 measured repetitions | Historical tables and plots in `results/performance/`; per-model medians use each phase’s solver timers. |
| Phase 2 strong scaling | 100 MiB prefix; 29 iterations to L1 tolerance 1e-6 | Sequential; OpenMP 1/2/4/8; MPI 1/2/4 | Three-run medians on one WSL2 host. MPI P=8 skipped. Partition edge imbalance and communication cost limit scaling. |
| Phase 2 weak scaling | Nested induced prefix subgraphs, about 2M retained edges/rank | MPI 1/2/4; P=8 skipped | P=2 remains near P=1, but P=4 time and efficiency worsen as graph prefix composition and communication change. Not independent data sharding. |
| Phase 3 comparison | 100 MiB, 500 MiB, full graph; one update from uniform rank | Native solver timers; Hadoop LocalJobRunner, 2 reducers, combiner off | One historical run per cell. Hadoop wall time includes JVM/job/shuffle; native cells do not. No speedup ratio is claimed. |

The measurements show that increasing threads/processes does not guarantee proportional acceleration. Pull updates have substantial memory traffic; parallel execution adds reductions, barriers, scheduling and (for MPI) communication. MPI’s P=4 edge distribution was highly uneven, and all ranks initially held a full graph copy. Hadoop performs more orchestration and state movement than these small-input native jobs. The data do not measure a distributed Hadoop crossover or multi-node MPI behavior.

## 9. Correctness and validation

The latest recorded test suite results are in `evidence/verification/` and are newly executed during remediation:

| Test group | Latest result | Scope |
|---|---|---|
| Sequential/OpenMP and preprocessing | PASS; PageRank suite plus 5 preprocessing tests | `final_core_regression.log`; `final_preprocessing_tests.log` |
| MPI partitioning and PageRank | PASS; 13/13 at P=1/2/3/4 | `final_mpi_regression.log`; one host |
| Phase 3 build and pipeline | PASS; build exit status 0 and 2 pipeline tests | `evidence/verification/final_streaming_build_20261222.log`; `final_pipeline_regression.log` |
| TCP PageRank query service | PASS; 3 loopback end-to-end tests | `final_tcp_regression.log`; tiny fixture |
| Original PageRank Hadoop integration | PASS; 2/2 Hadoop 3.4.2 LocalJobRunner tests | `final_hadoop_pagerank_regression.log`; no cluster claim |
| Top-k MapReduce integration | PASS; 4/4 including LocalJobRunner; expected output matched | `evidence/bonus/hadoop_streaming/final_hadoop_topk_regression.log`; verified output and counters adjacent |
| Existing reference tests | PASS; 7/7 | `evidence/bonus/hadoop_streaming/final_reference_tests.log` |
| Full dataset validation | NOT RUN during latest verification | Historical manifest remains; no current full scan claim |

Complete outputs are in `evidence/verification/`. `hadoop_validation.csv` records all-vertex Hadoop-versus-Sequential errors; direct per-vertex errors against OpenMP/MPI were not located. `local_correctness.csv` is a superseded snapshot. Historical benchmarks are not new runs.

## 10. Challenges, limitations and lessons

The main engineering trade-off was retaining a common numerical objective while adapting data ownership and iteration boundaries. MPI loads the full graph on each process before partitioning, so memory limits skipped P=8; despite nonblocking calls, the experiment did not find a consistent blocking/nonblocking timing advantage. The measured partition edge counts differed substantially at P=4, weakening the ideal equal-work assumption. Scaling was single-host WSL2, weak-scaling inputs were nested prefixes, and communication tests used another environment. Cache counters were unavailable, so locality discussion is based on traversal/microbenchmark timings rather than hardware miss counts.

For Hadoop, each iteration is a separate job and full state is materialized, scanned for dangling rank and checked at the driver. Startup and shuffle costs dominate these one-update LocalJobRunner comparisons. Dependency setup required a project-local Java runtime and checksum-pinned Hadoop 3.4.2 JARs; successful local integration tests now demonstrate actual Streaming mapper/reducer execution. This does not turn LocalJobRunner into a distributed test. Four historical full-graph distributed attempts failed or remained incomplete. HDFS eventually showed healthy diagnostics after a degraded snapshot and a tiny fixture passed post-recovery, but there is no full-graph successful output or recovery correctness check.

The manifest’s full dataset facts and historical experiments were not recomputed in the latest verification. The report also lacks direct per-vertex comparison against OpenMP and MPI for the full three-size Hadoop table. The final presentation/demo was not found in the accessible repository. The course brief’s original PDF was not visually inspected, so official compliance is unverified even though the user supplied a readable text transcription earlier in the conversation.

## 11. Conclusion and future work

All four core models and both optional extensions are implemented. Evidence includes native performance/scaling, memory/communication studies, historical HDFS/YARN observations, actual Hadoop 3.4.2 LocalJobRunner integration, and loopback TCP queries. The top-k analysis returns the expected fixture output; the PageRank LocalJobRunner suite passes 2/2, the top-k suite 4/4, and TCP tests 3/3. The central findings are that OpenMP gains depend on input size, MPI P=4 improves over MPI P=1 but remains limited by imbalance and communication, and Hadoop’s measured one-update startup/shuffle costs far exceed native solver times at the tested sizes.

Next work should run the full dataset validator on adequate memory, collect balanced/multi-node MPI measurements including P=8, and run the full graph on a functioning Hadoop cluster with verified post-failure output. Direct Hadoop per-vertex comparisons against OpenMP and MPI, repeated distributed timing, and a cluster-size crossover experiment would strengthen the performance conclusions. The team should also confirm administrative cover details and provide the course presentation/demo if required. None of those missing results is inferred in this report.

## References

1. J. Leskovec and A. Krevl, [SNAP LiveJournal dataset](https://snap.stanford.edu/data/soc-LiveJournal1.html); project documentation identifies this source.
2. Apache Hadoop Streaming/HDFS documentation; the recorded Phase 3 environment identifies Hadoop 3.4.2.
3. Project source and experiment artifacts cited above; see `FINAL_EVIDENCE_INDEX.md` for evidence paths and scope.

## Appendix. Evidence and reproduction index

| Evidence set | Main repository paths | What it supports |
|---|---|---|
| Dataset and preprocessing | `data/phase3/manifests/dataset_manifest.csv`; `preprocessing/preprocess.py`; `tests/test_preprocessing.py` | Historical graph counts and hashes; current accepted-record count behavior and focused regression. |
| Phase 1 experiments | `results/performance/`; `results/memory/`; `plots/performance/`; `plots/memory/` | Repeated OpenMP timings, locality, false-sharing, synchronization and RSS evidence; no hardware cache counters. |
| Phase 2 experiments | `results/phase2/scaling/`; `results/phase2/communication/`; `plots/phase2/`; `report/phase2/figures/phase2_dataflow.png` | Single-host strong/weak scaling, communication results and architecture diagram. |
| Phase 3 operations | `results/phase3/runtime/`; `results/phase3/hdfs/`; `results/phase3/failure/`; `report/phase3/screenshots/` | Historical LocalJobRunner comparison, HDFS replication and failure observations; full-graph distributed attempts did not succeed. |
| Current test evidence | `evidence/verification/`; `evidence/bonus/hadoop_streaming/` | Preprocessing/core, MPI, pipeline, Hadoop PageRank, top-k and reference test logs; commands are detailed in `FINAL_EVIDENCE_INDEX.md`. |
| Bonus screenshots and output | `evidence/bonus/screenshots/`; `evidence/bonus/hadoop_streaming/topk_localjobrunner_verified.tsv` | User-provided TCP/top-k terminal captures and saved LocalJobRunner output. |

The full dataset command, which was not rerun in the latest verification, is `bash tests/phase3/data_validation/run_tests.sh`. The evidence index and detailed inventory retain paths for additional logs, CSVs, screenshots and audits.
