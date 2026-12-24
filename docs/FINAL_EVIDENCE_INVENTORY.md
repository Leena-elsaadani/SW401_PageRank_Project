# SW401 Final Evidence Inventory

Inventory date: 2026-12-22. Paths are relative to repository root. Status judgments refer to evidence sufficiency for the stated narrow claim. Files are grouped by phase/requirement; repeat-run directories contain many files and are identified by exact run path/pattern. Binary report text was extracted from DOCX package XML; screenshots were opened and visually inspected where listed.

## Assignment and project-wide evidence

| ID | Filename / relative path | Type | Phase | Requirement supported | What it demonstrates | Sufficient? | Related evidence / limits |
|---|---|---|---|---|---|---|---|
| G01 | `SW401_Phase2_Team_Implementation_Guide_Team_Ready.docx` | DOCX | 2 | Team plan, MPI and evidence approach | Phase 2 implementation plan; explicitly says official brief is authoritative | Partial | Not the official course description |
| G02 | `SW401_Phase3_Four_Member_Implementation_Guide_UPDATED.docx` | DOCX | 3 | Phase 3 planned requirements | Lists mapper/reducer, correctness, HDFS, three sizes, combiner, failure, report/demo requirements | Partial | Working guide, not authoritative course document |
| G03 | Official SW401 course project description PDF | PDF | All | Exact requirements | Not located in workspace | No | Must be obtained; prevents exact official compliance validation |
| G04 | `README.md`, `src/README.md`, `data/README.md` | Markdown | All | Navigation/reproducibility | Project overview and component guidance | Partial | Cite together with phase-specific runbooks |
| G05 | `docs/phase3/PHASE3_TECHNICAL_REVIEW.md` | Markdown | 3 | Prior audit findings | Previous independent Phase 3 review | Partial | Existing untracked document, not modified by this audit |
| G06 | `docs/phase3/PHASE3_REVIEW_EVIDENCE.md` | Markdown | 3 | Prior test evidence | Prior review commands/constraints and result excerpts | Partial | Contains interrupted data test record |

## Phase 1 — dataset, preprocessing and correctness

| ID | Filename / relative path | Type | Requirement | What it demonstrates | Sufficient? | Related evidence / limits |
|---|---|---|---|---|---|---|
| P1-01 | `data/raw/soc-LiveJournal1.txt.gz` | Gzip data | Dataset source | Compressed original available in workspace | Partial | Source URL/provenance is in data docs |
| P1-02 | `data/raw/soc-LiveJournal1.txt` | Text data | Raw dataset | Raw edge file present, ~1.081 GB | Pass for presence | Pair with preprocessing and counts |
| P1-03 | `data/processed/livejournal_clean.txt` | Text data | Clean full dataset | Cleaned 1,011,604,076-byte edge list | Pass for presence | Manifest records counts/SHA; validation timed out in prior review |
| P1-04 | `data/samples/livejournal_100MB.txt` | Text data | Smaller sample | Prefix sample, 104,857,589 bytes | Pass for presence | Manifest and Phase 3 report identify prefix method |
| P1-05 | `data/samples/livejournal_500MB.txt` | Text data | Larger sample | Prefix sample, 524,287,992 bytes | Pass for presence | Same limit |
| P1-06 | `preprocessing/preprocess.py` | Python | Reproducible preprocessing | Source preprocessing program included | Partial | Final report should include exact invocation/version and output validation |
| P1-07 | `data/phase3/manifests/dataset_manifest.csv` | CSV | Counts, sizes, hashes, sampling | Records 4,847,571 logical vertices; edge counts 8,015,157/37,672,977/68,993,773; SHA-256 | Partial | Direct file scan test exists but did not finish during prior review |
| P1-08 | `data/phase3/README.md`, `data/README.md` | Markdown | Dataset semantics | Explains graph/input conventions and sampling | Partial | Documentation claims should be backed by completed validation |
| P1-09 | `src/sequential/graph.{h,cpp}`, `pagerank.{h,cpp}`, `main.cpp` | C++ | Sequential baseline | Graph representation, parsing and PageRank implementation | Pass with tests | Cross-check duplicate/ID semantics with native and Hadoop paths |
| P1-10 | `tests/test_pagerank.cpp`, `tests/run_tests.sh` | C++/shell | Sequential correctness | Unit suite exists; Phase 2 report records successful historic output | Partial | Historic test report is not independently repeated here |
| P1-11 | `src/openmp/pagerank_omp.{h,cpp}`, `src/openmp/main.cpp` | C++ | OpenMP implementation | Parallel solver included | Pass with recorded comparison | Thread benchmarks under results/performance and benchmark_validation |
| P1-12 | `results/benchmark_validation/20261116T170224Z/`, `...170356Z/`, `...170540Z/`, `...171048Z/`, `...173534Z/`, `...191126Z/`, `...191235Z/`, `...191616Z/` | CSV/JSON/log | Thread performance/correctness | Raw runs, manifests, environments, summaries, generated reports and logs | Partial | Multiple validations; canonical run selection should be explicit |
| P1-13 | `results/performance/20261116T202720Z/`, `...203814Z/` | CSV/JSON/log | 100/500 MB performance | Raw repeated runs, summary/metrics/environment/build logs | Pass for those experiments | No full-dataset run in this group; timing scope is solver-oriented |
| P1-14 | `plots/performance/20261116T202720Z/*.png`, `plots/performance/20261116T203814Z/*.png` | Plots | Speedup/efficiency/runtime | Seven plots per dataset: comparison, runtime, speedup, efficiency, OpenMP speedup, Amdahl, Karp–Flatt | Partial | 100/500 MiB only; performance report notes invalid serial fractions |
| P1-15 | `report/performance_evaluation.md` | Markdown | Performance analysis | Includes environment, results, speedup/efficiency and theoretical discussion | Partial | Multiple datasets; no integrated all-phase final report |
| P1-16 | `results/memory/profiles/csr_100MB_summary.csv`, `csr_500MB_summary.csv`, `csr_full_summary.csv`, `memory_summary.csv` | CSV | Profiling/memory | Three trials, wall time and RSS; memory summary says profiler `time` | Partial | Cache-reference/miss/cycle fields blank |
| P1-17 | `results/memory/{100MB,500MB,full}/csr_locality.csv`, `csr_locality_summary.csv` | CSV | Cache-sensitive locality | Ordered vs shuffled traversal medians and slowdown | Pass for locality microbenchmark | Not PageRank hardware cache-counter attribution |
| P1-18 | `results/memory/{100MB,500MB,full}/false_sharing.csv`, `false_sharing_summary.csv` | CSV | False sharing | Three-trial packed/padded throughput at 1/2/4/8 threads | Pass for microbenchmark | Not direct PageRank speedup |
| P1-19 | `results/memory/{100MB,500MB,full}/sync_overhead.csv`, `sync_overhead_summary.csv` | CSV | Synchronization overhead | Barrier/reduction timing at 1/2/4/8 threads | Pass for microbenchmark | Environment-specific |
| P1-20 | `plots/memory/{csr_locality,false_sharing,peak_memory,profile_runtime,sync_overhead}.png` | Plot | Memory hierarchy | Five visual summaries | Partial | Peak/profile plots need careful labels because cache counts unavailable |
| P1-21 | `report/member4_memory_analysis.md` | Markdown | Memory interpretation | Explicitly states `perf` unavailable and fallback used | Pass for limitation disclosure | Not final integrated report |
| P1-22 | `benchmarks/memory/*` | C++/shell/Python/Makefile | Repeatability | Implementations and scripts for locality, false sharing, sync, profile and plotting | Pass for included method | Running not repeated in this audit |

## Phase 2 — MPI, scaling and communication

| ID | Filename / relative path | Type | Requirement | What it demonstrates | Sufficient? | Related evidence / limits |
|---|---|---|---|---|---|---|
| P2-01 | `src/mpi/partitioning/{partition.h,partitioner.h,partitioner.cpp}` | C++ | Decomposition | Deterministic local ownership and ghost metadata | Pass with tests | Every rank initially loads full graph, documented limitation |
| P2-02 | `src/mpi/pagerank/{mpi_pagerank.h,mpi_pagerank.cpp,main.cpp,README.md}` | C++/Markdown | MPI PageRank | Point-to-point ghost exchange, nonblocking requests, collectives and validation mode | Pass for implementation evidence | Historic MPI runtime tests documented in report |
| P2-03 | `tests/phase2/partitioning/test_partitioning.cpp`, `tests/phase2/mpi_pagerank/*`, `tests/run_tests.sh` | C++/shell | MPI tests | Partition and correctness tests; test runners | Partial | Prior Phase 2 report says MPI runtime launch blocked in that environment; scaling evidence independently includes verification |
| P2-04 | `benchmarks/phase2/scaling/{scaling_runner.py,analyze_scaling.py,run_strong_scaling.sh,run_weak_scaling.sh,benchmark_mpi.sh}` | Python/shell | Scaling method | Automated runs/analysis | Pass for scripts | No run here |
| P2-05 | `results/phase2/scaling/strong/20261212T104328Z/raw_runs.csv` | CSV | Strong scaling | Repeated raw measurements, correctness and failures | Pass for recorded run | Single WSL2 host; MPI P=8 memory-skipped |
| P2-06 | `results/phase2/scaling/strong/20261212T104328Z/summary.csv`, `summary.md`, `environment.json`, `datasets.json` | CSV/Markdown/JSON | Strong scaling summary | Medians and configuration; P=1/2/4 available, P=8 explicitly absent | Pass for stated scope | Manifest pending bookkeeping noted in report |
| P2-07 | `plots/phase2/scaling/strong/20261212T104328Z/*.png` | Plots | Strong scaling | Seven plots: runtime, speedup, efficiency, communication, edge balance, end-to-end wall and cross-model | Partial | P=8 missing; visual evidence corresponds to summary |
| P2-08 | `results/phase2/scaling/weak/20261212T105428Z/raw_runs.csv` | CSV | Weak scaling | Repeated run records for nested generated graphs | Pass for recorded P=1/2/4 | P=8 skipped |
| P2-09 | `results/phase2/scaling/weak/20261212T105428Z/summary.csv`, `summary.md`, `environment.json`, `datasets.json` | CSV/Markdown/JSON | Weak scaling summary | Approximately 2M edges/process P=1/2/4; P=8 not run | Partial | Prefix induced subgraphs filter boundary edges; not independent shards |
| P2-10 | `plots/phase2/scaling/weak/20261212T105428Z/*.png` | Plots | Weak scaling | Runtime, ratio, efficiency, edge balance, end-to-end, communication | Partial | P=8 no datapoint |
| P2-11 | `benchmarks/phase2/communication/ping_pong.cpp`, `scripts/phase2/run_communication.sh` | C++/shell | Ping-pong | Two-rank message-size latency/bandwidth benchmark source | Pass for implementation | Run data below |
| P2-12 | `results/phase2/communication/ping_pong.csv`, `ping_pong_summary.csv` | CSV | Ping-pong experiment | 1,000 samples per size, round-trip and estimated one-way latency, effective bandwidth | Pass for recorded experiment | Shared Codespaces environment, not PageRank performance |
| P2-13 | `results/phase2/communication/ping_pong_latency.png`, `ping_pong_bandwidth.png` | Plots | Ping-pong | Latency/bandwidth curves | Partial | Environment-specific |
| P2-14 | `benchmarks/phase2/communication/overlap.cpp`, `results/phase2/communication/overlap.csv`, `overlap_summary.csv`, `overlap_comparison.png` | C++/CSV/plot | Overlap | Blocking/nonblocking timing data across message sizes, 100 samples in summary | Partial | Repeated data below is stronger |
| P2-15 | `results/phase2/communication/overlap_repeat.csv`, `overlap_repeat_summary.csv` | CSV | Repeated overlap | 500 samples per mode at 16/64/256 KiB; medians nearly equal | Pass for measurement | Does not demonstrate consistent runtime improvement |
| P2-16 | `report/phase2/phase2_final_report.md`, `report/phase2/phase2_final_report.pdf` | Markdown/PDF | Phase 2 synthesis | Full Phase 2 design, result tables/figures, limitations and environment | Pass for Phase 2 report | Not the required whole-project final report |
| P2-17 | `report/phase2/figures/phase2_dataflow.{png,svg}`, `report/phase2/figures/draw_phase2_dataflow.py` | Diagram/source | Architecture | MPI data flow and source for diagram | Pass for artifact | No final integrated report |
| P2-18 | `report/phase2/demo_two_minutes.md` | Markdown | Demo preparation | Speaking/demo outline | Partial | Not a presentation or recording |

## Phase 3 — Hadoop, HDFS, combiner and failure

| ID | Filename / relative path | Type | Requirement | What it demonstrates | Sufficient? | Related evidence / limits |
|---|---|---|---|---|---|---|
| P3-01 | `src/hadoop/{mapper.cpp,reducer.cpp,combiner.cpp,prepare.cpp,records.h,group.h,verify.cpp,baselines.cpp}` | C++ | Streaming implementation | Mapper contribution/state contract; combiner aggregation; reducer update; preparation and helpers | Pass for source inspection | Distributed deployment is separate requirement |
| P3-02 | `scripts/phase3/{streaming.py,run_streaming.sh,run_combiner_experiment.sh,run_comparison.sh,comparison.py,build_streaming.sh,setup_local.sh}` | Python/shell | Driver and reproducibility | Local/HDFS mode, iteration, counters, comparison and setup flow | Pass for available workflow | Setup downloads pinned external dependencies; not run in this audit |
| P3-03 | `scripts/phase3/README.md` | Markdown | Running Hadoop pipeline | Documents record formats, local tests and HDFS handoff | Partial | Documentation alone does not prove distributed execution |
| P3-04 | `tests/phase3/streaming/test_pipeline.py`, `test_hadoop.py`, `tests/phase3/mapreduce_testing/*` | Python | Mapper/reducer/driver correctness | Pipeline and LocalJobRunner test suites included | Partial | Historic screenshot/log evidence exists; not re-executed here due missing Hadoop build/runtime |
| P3-05 | `data/phase3/fixtures/tiny_graph_nodes.tsv`, `expected_one_iteration.tsv`, `fixtures/README.md` | TSV/Markdown | Graph edge cases/reference | Seven-vertex graph, duplicate and loop cases, isolates/dangling, reference output | Pass for fixture artifacts | Test outputs/screenshots link it to local execution |
| P3-06 | `results/phase3/runtime/comparison.csv` | CSV | Three-size model comparison | Serial/OpenMP/MPI and Hadoop one-step times; Hadoop labelled local, two reducers | Partial | One observation; timing scopes differ; not distributed speedup |
| P3-07 | `results/phase3/runtime/hadoop_validation.csv` | CSV | Numerical correctness | Vertex counts, rank sum, maximum absolute error on three inputs | Pass for recorded comparison | Historical measured artifact; not reproduced now |
| P3-08 | `results/phase3/runtime/hadoop_counters.csv`, `results/phase3/job_summaries.txt` | CSV/TXT | Hadoop counters and job details | Local job counters/output records and summaries | Partial | LocalJobRunner; not all HDFS/YARN counters |
| P3-09 | `results/phase3/correctness/local_correctness.csv` | CSV | Local correctness | Tiny/reference comparison evidence | Partial | Pair with source/test report |
| P3-10 | `results/phase3/combiner/combiner_counters.csv` | CSV | Combiner experiment | Tiny local paired off/on counters, 469→389 shuffle bytes, 16→13 reduce input | Pass for reduced shuffle | One run/mode; no robust runtime benefit conclusion |
| P3-11 | `report/phase3_member4_streaming.md`, `report/phase3_member4_streaming.docx` | Markdown/DOCX | Phase 3 analysis | Three-size measurements, correctness, combiner, limitations | Partial | Member report, not integrated final report |
| P3-12 | `report/phase3/screenshots/combiner.png` | PNG screenshot | Combiner | Visually shows off/on map/combine/shuffle counters: 16, 0/0, 469 vs 16,16/13,389 | Partial | Terminal capture; no repeated timing distribution |
| P3-13 | `report/phase3/screenshots/jobs.png` | PNG screenshot | Successful local job/output | Shows five “completed successfully” job IDs and seven output ranks | Partial | Fixture output; does not establish YARN full-graph run |
| P3-14 | `report/phase3/screenshots/runtime.png` | PNG screenshot | Three-size comparison | Shows reported four-model times for 100MB, 500MB, full | Partial | Hadoop says scope `job`; report clarifies local and different boundaries |
| P3-15 | `report/phase3/screenshots/validation.png` | PNG screenshot | Correctness | Shows two test passes and three Hadoop rank sums/max errors | Partial | Screenshot’s test is `test_pipeline.py`; limited visible test coverage |
| P3-16 | `cluster/docker-compose.yml`, `cluster/Dockerfile`, `docs/phase3/hadoop_environment.md` | YAML/Docker/Markdown | HDFS/YARN topology/configuration | Multi-container one-host Hadoop setup and environment guidance | Partial | Config is not proof of an active cluster at submission |
| P3-17 | `results/phase3/hdfs/upload_listing.txt`, `fsck_before.txt`, `fsck_after_replication_change.txt`, `dfsadmin_report.txt` | TXT | HDFS files/blocks/replication | HDFS listing and filesystem health/replica records | Pass for recorded snapshots | Historic snapshots, not live current cluster |
| P3-18 | `results/phase3/hdfs/replication_experiment.csv` | CSV | Replication change | 8 blocks, factor 2 to 3, under-replicated 0 in both states | Pass for recorded experiment | Does not itself demonstrate MapReduce recovery |
| P3-19 | `results/phase3/hdfs/screenshots/datanode_information.png` | PNG screenshot | DataNodes | Visually shows three in-service DataNodes, block usage and Hadoop 3.4.2 | Partial | UI snapshot; not failure timeline |
| P3-20 | `results/phase3/hdfs/screenshots/directory.png` | PNG screenshot | HDFS upload and replication | Visually shows 100MB/500MB/full files in `/sw401/phase3/input/`, replication 2 and 128MB block size | Pass for visible upload/config snapshot | Does not prove all blocks live or job succeeded |
| P3-21 | `docs/phase3/consistency_replication.md` | Markdown | Consistency/fault discussion | Describes file-close/hflush visibility, immutable iterations, task commit and limitations | Partial | Expand stale replica and cost discussion if official brief requires |
| P3-22 | `results/phase3/failure/FAILURE_REPORT.md`, `failure_timeline.csv`, `rereplication.csv` | Markdown/CSV | Failure/recovery | Four failed/incomplete full graph attempts; degraded and recovered observations; incomplete re-replication series | Partial | `rereplication.csv` only header; no full-graph successful recovery |
| P3-23 | `results/phase3/failure/full_graph_attempts/*.log`, `driver-*.log` | Logs | Actual full graph failures | Job/task failures, resource/block errors and client state | Partial | Evidence of failed attempts; no completed full-graph result |
| P3-24 | `results/phase3/failure/diagnostics-degraded-20261222T1800Z/*`, `diagnostics-recovered-20261222T1804Z/*` | Logs/TXT | Cluster fault state | Container, YARN, DataNode, fsck and resource snapshots before/after recovery | Partial | Snapshot evidence; not a full recovery correctness test |
| P3-25 | `results/phase3/failure/tiny_sample_post_recovery.csv`, `.log`, `tiny_cluster_check.csv` | CSV/log | Post-recovery correctness | Tiny fixture pass after cluster recovery | Partial | Seven vertices; not full graph |
| P3-26 | `results/phase3/failure/screenshots/hadoop.png` | PNG screenshot | YARN job status | Visually shows 3 applications, 2 succeeded and 1 failed; node metrics include one lost node | Partial | Screenshot does not identify dataset size, full output correctness or causality |

## Individual screenshot inventory

The seven Phase 3 screenshots above were each opened with the image viewer. The three Phase 3 report terminal images are legible and show outputs/counters, but none is a screenshot of a distributed successful full-graph job. The HDFS directory and DataNode UI captures are legible. The YARN image is legible, but conveys mixed successful/failed applications and one lost node; it cannot alone prove full-graph recovery. Other plot PNGs are generated charts rather than terminal evidence; they were identified by path and image dimensions but not individually interpreted as evidence beyond their associated reports/CSV summaries.

## Other repository evidence and artifact gaps

| ID | Filename / relative path | Type | Phase | What it demonstrates | Sufficiency / limits |
|---|---|---|---|---|---|
| X01 | `results/benchmark_pilot/20261116T201447Z/*` | CSV/JSON/log/report | 1 | Earlier pilot measurements and environment | Supporting history; not canonical final results without report reference |
| X02 | `results/benchmark_validation/*` and corresponding `plots/benchmark_validation/*` | CSV/JSON/log/PNG | 1 | Several tiny-graph validation/parallel-analysis runs | Redundant run variants; report should identify selected canonical run |
| X03 | `results/performance/*` and `plots/performance/*` | CSV/JSON/log/PNG | 1 | 100/500MB performance, three-run logs and figures | Full dataset appears in other memory/Phase 3 evidence, not these runs |
| X04 | `results/memory/*`, `plots/memory/*` | CSV/PNG | 1 | Locality, synchronization, false sharing, process profiling | Strong supporting evidence; no hardware cache counters |
| X05 | `results/phase2/*`, `plots/phase2/*` | CSV/JSON/Markdown/PNG | 2 | Scaling/communication raw results and derived charts | Good recorded evidence with skipped P=8 configurations |
| X06 | `results/phase3/*` | CSV/TXT/Markdown/log/PNG | 3 | Correctness, runtime, counters, HDFS and failure evidence | Includes LocalJobRunner and failed full-graph logs; scope is explicit in reports |
| X07 | `report/phase2/phase2_final_report.pdf` | PDF | 2 | Phase 2 report is packaged | Does not fulfill final full-project report |
| X08 | `report/phase2/demo_two_minutes.md` | Markdown | 2 | Demo outline | No presentation deck or actual recording found |
| X09 | Video/presentation files (`*.mp4`, `*.pptx`) | — | All | Final presentation/demo | None located in repository file inventory |
| X10 | ignored/untracked files | Mixed | All | Potential evidence | Repository inventory included accessible files outside `.git`; current `build/` may contain ignored local state. No hidden external mount evidence was established. Git status showed only the two earlier Phase 3 review documents untracked before this audit. |

## Evidence limitations and reconciliation notes

1. The official project-description PDF was not accessible in the workspace. The two DOCX guides are implementation plans and cannot replace it.
2. Dataset files are physically present, but the prior review’s full SHA/manifest validation did not complete; the manifest is recorded evidence, not a newly completed independent check.
3. Phase 2 scaling artifacts are strong historic evidence. P=8 is explicitly skipped; this is not evidence of failure of the implementation but leaves that configuration unmeasured.
4. Phase 3 Hadoop correctness and timings are historical LocalJobRunner evidence. Do not describe them as distributed YARN results.
5. HDFS upload/replication snapshots and YARN failure screenshots are individually inspected, but a successful full-graph post-failure result is absent by the failure report’s own account.
6. No final all-phase report, final slide deck, or demo recording was found. The Phase 2 PDF and Phase 3 member report do not jointly constitute the required integrated report unless the course explicitly allows separate submissions.

## Current-state addendum — 2026-12-23

This inventory's tables reflect the 2026-12-22 audit snapshot. The official course PDF has since been added at repository root but remains unverified because it could not be previewed reliably. The integrated report and PDF are now present. Current bonus evidence includes user-supplied screenshots `evidence/bonus/screenshots/tcp_query_tests.png` (3/3 loopback tests), `topk_integration_tests.png` (4/4 LocalJobRunner integration suite), and `topk_localjobrunner_output.png` (actual top-three fixture output and counters); all three are individually inspected and included as Figures 12–14 in the integrated report. The full image-path inventory is now 88 paths at `evidence/verification/visual_inventory_paths.txt` and `report/FINAL_EVIDENCE_INVENTORY.md`.

Current test outcomes and logs are authoritative in `report/FINAL_EVIDENCE_INDEX.md`. In brief: preprocessing 5 passed and core wrapper passed; MPI P=1–4, Phase 3 build/pipeline and reference tests passed; TCP 3/3; original Hadoop PageRank LocalJobRunner 2/2; top-k LocalJobRunner 4/4. These local executions do not establish distributed Hadoop success. No full-graph distributed Hadoop success or full-graph recovery has been shown. Historical records listed above are preserved and should be interpreted with their original scope.
