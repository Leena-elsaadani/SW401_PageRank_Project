# SW401 Comprehensive Evidence and Test Matrix

Audit snapshot date 2026-12-22; HEAD `8f17d16`. Paths are repository-relative. Historical evidence is distinguished from commands executed in that audit. “Inspected” means file content/source was examined; screenshots marked visually inspected were opened. Current follow-up status is recorded in the addendum below; the original tables remain a historical snapshot and are not the latest test status.

## Official assignment and project-wide requirement traceability

| ID | Requirement | Implementation | Test | Experiment/result | Visual/report | Status | Remaining evidence/action |
|---|---|---|---|---|---|---|---|
| R00 | Official requirements for every phase | — | — | — | No official course PDF in repository | NOT VERIFIABLE | Obtain PDF; this matrix cannot certify unlisted wording |
| R01 | Reproducible complete repository | README, source, scripts, tests, dataset docs | Test scripts present | Historical CSV/logs | Phase reports | PARTIAL – INCOMPLETE | Integrated final report, final demo/presentation, clean documented setup |
| R02 | Final 6–8 page all-phase report | — | — | — | Only Phase 2 PDF and separate member reports | MISSING – NO EVIDENCE | Produce integrated report and check final page count |
| R03 | Final presentation and live/recorded demo | — | — | — | `report/phase2/demo_two_minutes.md` is an outline | MISSING – NO EVIDENCE | Submit slides and show/record demo |

## Phase 1 requirement matrix

| ID | Requirement | Implementation/evidence paths | Tests and result | Status / limitation |
|---|---|---|---|---|
| P1R1 | Dataset appropriate, sourced, raw/clean sizes and edges | `data/README.md`; `data/raw/soc-LiveJournal1.txt[.gz]`; `data/processed/livejournal_clean.txt`; `data/phase3/manifests/dataset_manifest.csv` | `tests/phase3/data_validation/test_data_validation.py::test_manifest_datasets_are_present_and_match_measured_content` (prior review started, scan incomplete) | PARTIAL: files and manifest present; independent full validation did not complete |
| P1R2 | Preprocessing reproducible; smaller datasets documented | `preprocessing/preprocess.py`; `data/README.md`; `data/phase3/README.md`; 100/500MB samples; manifest rows | `test_samples_are_exact_prefixes_of_cleaned_edge_list` exists | PARTIAL: script/docs present; validation execution incomplete |
| P1R3 | Directed graph, duplicates, self-loop, isolates and dangling semantics | `src/sequential/graph.cpp:75-98`; `src/sequential/pagerank.cpp:38-60`; fixture docs | `tests/test_pagerank.cpp`; Phase 3 fixture validation | PASS for code/tests inspected; parser malformed-line behavior is a limitation |
| P1R4 | Sequential baseline and convergence | `src/sequential/pagerank.cpp:12-89` | `tests/test_pagerank.cpp`; `bash tests/run_tests.sh` PASS in audit | PASS – VERIFIED for available unit suite |
| P1R5 | OpenMP genuine/race-safe and comparable | `src/openmp/pagerank_omp.cpp:43-91`; results/performance and benchmark_validation | Native tests; historical per-thread comparisons | PASS – VERIFIED for implementation/results; no race-detector result |
| P1R6 | 1/2/4/8 thread performance and repeated runs | `results/performance/20261116T202720Z/{raw_runs.csv,summary.csv,environment.json}`; `...203814Z/...`; plots/performance | Repeated runs and reports | PASS – VERIFIED for these configurations; not all full-dataset thread data |
| P1R7 | Speedup/efficiency/Amdahl/Gustafson | `report/performance_evaluation.md:87-132`; `benchmarks/run_performance.py`; generated plots | Derived outputs based on raw runs | PARTIAL: report properly refuses invalid Karp–Flatt estimates, so no valid serial fraction/projections are available |
| P1R8 | Memory hierarchy/cache-sensitive experiments | `results/memory/*`; `plots/memory/*`; `report/member4_memory_analysis.md` | Three trials in locality, false-sharing, sync summaries | PASS for standalone microbenchmarks |
| P1R9 | Hardware profiling/cache misses | `results/memory/profiles/memory_summary.csv`; profile logs; report | Three runs per graph label, profiler=`time` | PARTIAL: time/RSS/page-fault data only; cache/cycle fields blank; `perf` unavailable |
| P1R10 | Scheduling comparison | `src/openmp/pagerank_omp.cpp` uses no explicit schedule clause | No schedule benchmark located | MISSING unless not required by official PDF |

## Phase 2 requirement matrix

| ID | Requirement | Implementation/evidence paths | Tests/results | Status / limitation |
|---|---|---|---|---|
| P2R1 | Partition graph and explain ownership | `src/mpi/partitioning/partitioner.cpp:22-96`; partition docs/report | `tests/phase2/partitioning/test_partitioning.cpp` | PASS – VERIFIED by source and detailed invariants |
| P2R2 | Point-to-point and collectives | `src/mpi/pagerank/mpi_pagerank.cpp`; `src/mpi/pagerank/README.md` | MPI test suite, historical scale outputs | PASS source; current audit execution blocked |
| P2R3 | Nonblocking send/recv, completion, overlap | `src/mpi/pagerank/mpi_pagerank.cpp`; `benchmarks/phase2/communication/overlap.cpp` | `results/phase2/communication/overlap_repeat_summary.csv` | PASS implementation; measured advantage not established |
| P2R4 | Ping-pong latency/bandwidth | `benchmarks/phase2/communication/ping_pong.cpp`; `scripts/phase2/run_communication.sh` | `ping_pong.csv`, `ping_pong_summary.csv`, two plots | PASS historic evidence; separate shared environment |
| P2R5 | Strong scaling P=1/2/4/8 | Strong raw/summary at `results/phase2/scaling/strong/20261212T104328Z/` | Three runs P=1/2/4; P8 `memory_skipped` | PARTIAL; P8 unavailable |
| P2R6 | Weak scaling P=1/2/4/8 comparable work/process | Weak raw/summary at `results/phase2/scaling/weak/20261212T105428Z/`; generated datasets | Three runs P1/2/4, ~2M edges/process; P8 skipped | PARTIAL; induced nested prefixes filter crossing edges and vertices/process vary |
| P2R7 | Correctness across process counts | MPI suite and `max_correctness_error` raw/summary values | Historical P1/2/4 verified; P8 not run | PARTIAL; audit MPI execution blocked |
| P2R8 | Hardware/environment and honest topology | `report/phase2/phase2_final_report.md`; environment JSON | Single-host WSL2 report; communication report separate | PASS disclosure; no multi-node claim supported |

## Phase 3 requirement matrix

| ID | Requirement | Implementation/evidence paths | Test/result/screenshot | Status / limitation |
|---|---|---|---|---|
| P3R1 | Mapper output contribution and structure contract | `src/hadoop/mapper.cpp:7-14`; `src/hadoop/records.h` | `test_pipeline.py`; screenshot `report/phase3/screenshots/jobs.png` | PASS source + historic local evidence |
| P3R2 | Reducer aggregates incoming rank, damping, dangling mass | `src/hadoop/reducer.cpp:6-16`; driver `scripts/phase3/streaming.py:21-44,107-120` | Hadoop fixture/history | PASS: global D computed on full driver state and supplied to every reducer |
| P3R3 | Duplicate edges, self-loops, isolates/dangling and structure preservation | `prepare.cpp:12-27`, mapper/combiner/reducer; fixture files | Dataset/fixture tests and LocalJobRunner evidence | PASS source + historical fixture evidence |
| P3R4 | Iteration/convergence/output/failure handling | `streaming.py:47-137`; README | `tests/phase3/streaming/test_hadoop.py` source and historic job evidence | PARTIAL: code exists; integration suite not run in audit |
| P3R5 | Local Hadoop successful execution | `results/phase3/job_summaries.txt`; `results/phase3/runtime/*`; `report/phase3/screenshots/jobs.png` | Screenshot shows 5 completed local job IDs and fixture ranks | PASS for LocalJobRunner only |
| P3R6 | Distributed Hadoop/YARN full graph | `results/phase3/failure/full_graph_attempts/*.log`; failure report | `results/phase3/failure/screenshots/hadoop.png` shows 2 succeeded and 1 failed apps, one lost node | PARTIAL/NOT VERIFIED: no successful full-graph result; screenshot lacks dataset identity |
| P3R7 | Numerical correctness against Serial across three sizes | `results/phase3/runtime/hadoop_validation.csv`; comparison CSV | Screenshot `validation.png`; Phase 3 report | PASS historical local: max errors 2.37169e-20, 1.25361e-18, 1.08962e-17 |
| P3R8 | HDFS upload/fsck/blocks/DataNodes/replication change | `results/phase3/hdfs/{upload_listing.txt,fsck_before.txt,fsck_after_replication_change.txt,dfsadmin_report.txt,replication_experiment.csv}` | Individually viewed `directory.png`, `datanode_information.png` | PASS for recorded snapshots; not live current check |
| P3R9 | Three-size four-model runtime comparison | `results/phase3/runtime/comparison.csv`; member report | `report/phase3/screenshots/runtime.png` visually matches rows | PARTIAL: Hadoop LocalJobRunner and one measurement/size; different timing boundary |
| P3R10 | Combiner correctness and counters | `src/hadoop/combiner.cpp:5-9`; `results/phase3/combiner/combiner_counters.csv` | Screenshot `combiner.png` | PASS for record/shuffle reduction on tiny fixture; no robust runtime gain |
| P3R11 | Failure/recovery with successful output/correctness | `results/phase3/failure/FAILURE_REPORT.md`, logs, diagnostics, tiny sample | Screenshot `hadoop.png`; post-recovery tiny CSV/log | PARTIAL: full graph failed/incomplete; only tiny graph passed post recovery |
| P3R12 | Consistency/replication discussion | `docs/phase3/consistency_replication.md` | report cites HDFS and MapReduce behavior | PARTIAL: include stale-replica and stronger-guarantee costs explicitly if official requirement |

## Test suite inventory and test-level review

| Test ID | File/suite and cases | What it exercises / expected result | Audit execution | Historical evidence / weakness |
|---|---|---|---|---|
| T01 | `tests/test_pagerank.cpp` | Sequential graph/PageRank expected behavior and edge cases; compared rank vectors/iterations | Included via `bash tests/run_tests.sh`: PASS, exit 0 (`All PageRank tests passed.`) | Native implementation executed; inspect assertions, not only exit status |
| T02 | `tests/phase2/partitioning/test_partitioning.cpp` | Ownership ranges, exhaustive ownership, local CSR, ghost consistency, duplicates, loops, empty/N<P, invalid args | Not separately executed in this audit | Strong source-level assertions; command available in prior docs |
| T03 | `tests/phase2/mpi_pagerank/test_mpi_pagerank.cpp` | Sequential comparison; dangling/isolated/self-loop/duplicate/random/N<P/empty/max-iter/invalid partition/ghost exchange | Runner built then MPI failed at process launch; no test passed | Socket errno 1, PMIx listener initialization failure at P1–4 |
| T04 | `tests/phase2/mpi_pagerank/run_tests.sh` | Builds MPI test and executable, runs correctness P1–4 and CLI contract | Executed: FAIL/BLOCKED | Subsequent CLI assertions fail because MPI never launches; do not count as algorithm failures |
| T05 | `tests/phase3/data_validation/test_data_validation.py` | Manifest hashes/counts, malformed input, sample prefix, fixture semantics, expected vector | Not completed in this audit; prior attempt printed malformed test PASS then stalled during large file scan and was interrupted | Full scan can take >60s; incomplete suite is not a pass |
| T06 | `tests/phase3/streaming/test_pipeline.py::test_fixture` | Mapper/combiner/reducer pipeline against tiny reference | Executed as part of `python3 tests/phase3/streaming/test_pipeline.py`: ERROR | Missing `build/phase3/mapper` |
| T07 | `tests/phase3/streaming/test_pipeline.py::test_invalid` | Mapper rejects malformed data | Same execution: ERROR | Also missing mapper binary; expected behavior not tested |
| T08 | `tests/phase3/streaming/test_hadoop.py::test_global_mass_and_repeated_jobs` | LocalJobRunner with two reducers/three iterations, reference values and output parts | Not run | Code asserts full per-vertex output; requires Hadoop dependencies/binaries |
| T09 | `tests/phase3/streaming/test_hadoop.py::test_uniform_all_dangling_stops_after_one_job` | Early convergence/all dangling | Not run | Strong edge case in source, no fresh execution here |
| T10 | `tests/phase3/mapreduce_testing/test_reference_correctness.py` | Independent Python reference edge cases | Not run in audit | Historic report exists; not production mapper integration by itself |
| T11 | `benchmarks/test_run_performance.py` | Schedule, result parser, metrics, plotting and interruption semantics | Inspected, not run | Unit suite exists; relevant benchmark artifacts are historical |
| T12 | `benchmarks/phase2/scaling/test_scaling.py` | Scaling runner/analysis/generator | Inspected, not run | Historical generated outputs and scripts present |

### Test run log

Environment: repository WSL/Linux shell, Python 3.12, GCC and Open MPI installed; no `hadoop`/`hdfs` in PATH and no `build/phase3/mapper` binary. No dependencies installed and no Hadoop services started.

1. `bash tests/run_tests.sh` — exit 0; output `All PageRank tests passed.`
2. `bash tests/phase2/mpi_pagerank/run_tests.sh` — runner exit reflects failure; compilation succeeded with Open MPI C++ deprecation cast warnings. Execution failed repeatedly with `opal_ifinit: socket() failed with errno=1`, PMIx listener failed; P1/P2/P3/P4 correctness and CLI contract did not execute successfully.
3. `python3 tests/phase3/streaming/test_pipeline.py` — exit nonzero; `Ran 2 tests`, `FAILED (errors=2)`, both FileNotFoundError for `/home/leena-wsl/SW401_Project/build/phase3/mapper`.
4. `bash tests/phase3/data_validation/run_tests.sh` — prior review: one malformed-record test printed ok; manifest scan remained active >60s and was interrupted. Incomplete.

## Experiment inventory and result cross-checks

| Experiment | Raw evidence | Summary/report/plot | Parameters and recalculation | Assessment |
|---|---|---|---|---|
| Phase 1 100MB and 500MB thread performance | `results/performance/20261116T202720Z/raw_runs.csv`, `...203814Z/raw_runs.csv`; logs per run | `summary.csv`, `generated_report.md`, `metrics.json`, plots/performance subdirs | Repeated Sequential/OpenMP thread configurations, env JSON; derived charts generated from raw | Consistent artifact chain; reports distinguish solver times and unavailable theoretical values |
| Phase 1 tiny validation | `results/benchmark_validation/*/raw_runs.csv`, per-run logs | summary, metrics, generated report, 7 plots per validation timestamp | Tiny graph checks and OpenMP speedup/efficiency | Multiple timestamped variants; identify canonical run |
| Memory profiling | `results/memory/profiles/csr_*_summary.csv` | `memory_summary.csv`, report/plots | Three successful trials each: 100MB median 4.43s/145.316MiB; 500MB 20.15s/258.496MiB; full 39.56s/377.719MiB | `profiler=time`; no hardware cache-counter values |
| CSR locality | `results/memory/{100MB,500MB,full}/csr_locality.csv` | `csr_locality_summary.csv`, `plots/memory/csr_locality.png` | Ordered/shuffled medians and ratio (4.48x,3.44x,5.50x) | Standalone traversal experiment, not cache-miss counters |
| False sharing | `results/memory/{100MB,500MB,full}/false_sharing.csv` | summary and plot | Packed/padded counters at 1/2/4/8, three trials | Microbenchmark only |
| Synchronization | `results/memory/{100MB,500MB,full}/sync_overhead.csv` | summary and plot | Barrier/reduction ns per round, three trials | Microbenchmark only |
| MPI strong scaling | `results/phase2/scaling/strong/20261212T104328Z/raw_runs.csv` | `summary.csv`, `summary.md`, environment/dataset JSON, 7 plots | 3 successful measured runs P1/P2/P4; P8 skipped. P4 speedup 1.56765, efficiency 0.39191 recalc matches | Single-host; solver time, not multi-node |
| MPI weak scaling | `results/phase2/scaling/weak/20261212T105428Z/raw_runs.csv` | summary and 6 plots | Edges/process ~2M P1/2/4; P8 skipped; P4 efficiency 0.48728 recalc matches | Nested prefix-induced subgraphs, boundary edges filtered, vertices/process changes |
| MPI ping-pong | `results/phase2/communication/ping_pong.csv` | summary CSV and two plots | 1,000 samples per message size; max median effective BW listed at 256KiB ~13.22GB/s | Single-host/shared environment; small message medians noisy |
| MPI overlap | `overlap.csv`, `overlap_repeat.csv` | `overlap_summary.csv`, `overlap_repeat_summary.csv`, comparison plot | Repeat 500 samples/mode for 16/64/256KiB; medians close | No consistent nonblocking speedup |
| Hadoop three-size correctness/runtime | `results/phase3/runtime/comparison.csv`, `hadoop_validation.csv`, `hadoop_counters.csv`, job summaries | `report/phase3_member4_streaming.md`; runtime/validation screenshots | One update; d=.85; Hadoop LocalJobRunner, 2 reducers, combiner off. Rank errors 2.37e-20/1.25e-18/1.09e-17 | Historical local evidence; not distributed performance |
| Hadoop combiner | `results/phase3/combiner/combiner_counters.csv` | `report/phase3_member4_streaming.md`, `combiner.png` | Fixture, one run per mode, 16 map outputs; reduce 16→13; shuffle 469→389 bytes (17.06%) | Shuffle reduction supported; time gain not supported statistically |
| HDFS replication | `results/phase3/hdfs/replication_experiment.csv`, fsck files, upload listing | HDFS UI screenshots | 8 blocks; average replication 2.0→3.0; under-replicated 0 both snapshots | Recorded experiment, not live audit cluster check |
| Failure/recovery | `results/phase3/failure/full_graph_attempts/*.log`, diagnostics, `FAILURE_REPORT.md`, failure timeline | YARN screenshot; post-recovery tiny CSV/log | Four full graph failed/incomplete; degraded 1 live DN/32 under-replicated/7 missing; recovered snapshots healthy | No successful full-graph recovery; `rereplication.csv` header-only |

## Individual screenshot and visual artifact list

### Visually opened Phase 3 screenshots

| Path | Visible content | Requirement supported | Readability and sufficiency |
|---|---|---|---|
| `report/phase3/screenshots/combiner.png` | Terminal counters: off map 16/combine 0/0/shuffle 469; on map 16/combine 16/13/shuffle 389 | Combiner record/shuffle change | Readable; sufficient for visible local fixture counters, not runtime gain |
| `report/phase3/screenshots/jobs.png` | Five “completed successfully” local job IDs and seven fixture output ranks/adjacency | Local job completion and fixture output | Readable; not distributed YARN/full graph |
| `report/phase3/screenshots/runtime.png` | Three dataset rows, Serial/OpenMP/MPI/Hadoop values | Runtime table | Readable and agrees with CSV; scope differences still apply |
| `report/phase3/screenshots/validation.png` | Two tests passed; three rank sums and max error rows | Local pipeline/reference evidence | Readable; only two tests shown; not all suites |
| `results/phase3/hdfs/screenshots/datanode_information.png` | Hadoop 3.4.2 UI, three in-service DataNodes and block usage table | HDFS/DataNode inspection | Readable; snapshot only |
| `results/phase3/hdfs/screenshots/directory.png` | `/sw401/phase3/input/`; 100MB, 500MB, clean files; replication 2; 128MB block size | HDFS upload and configured replication | Readable; no PageRank job outcome |
| `results/phase3/failure/screenshots/hadoop.png` | YARN: 3 apps, 2 succeeded, 1 failed; one lost node; timestamps | Failure observation and some job completions | Readable but no dataset label or output correctness; not proof of full-graph recovery |

### Generated plots/diagrams not individually opened in this audit

The following groups were inventoried by path and associated CSV/report, but each image was not opened individually. This is a limitation, not a claim of visual inspection:

- `plots/benchmark_validation/<timestamp>/*.png` (seven charts in each of 170356Z, 170540Z, 171048Z, 173534Z, 191235Z and 191616Z groups; 170224Z/191126Z do not have matching full plot sets in the listing).
- `plots/performance/20261116T202720Z/*.png` and `plots/performance/20261116T203814Z/*.png` (seven charts each).
- `plots/phase2/scaling/strong/20261212T104328Z/*.png` (seven charts) and `plots/phase2/scaling/weak/20261212T105428Z/*.png` (six charts).
- `plots/memory/{csr_locality,false_sharing,peak_memory,profile_runtime,sync_overhead}.png`.
- `results/phase2/communication/{overlap_comparison,ping_pong_bandwidth,ping_pong_latency}.png`.
- `report/phase2/figures/phase2_dataflow.png` and `.svg`.

## Relevant report/document inventory and discrepancies

| Path | Type/content | Audit note |
|---|---|---|
| `report/phase2/phase2_final_report.md`, `.pdf` | Phase 2 report | Detailed phase report, not project-wide final report |
| `report/phase2/phase2_summary.md` | Markdown | Summarizes code, tests, MPI and environment limitations |
| `report/performance_evaluation.md` | Markdown | Phase 1 parallel performance and theoretical analysis |
| `report/member4_memory_analysis.md` | Markdown | Memory microbenchmarks; explicit no-perf limitation |
| `report/phase3_member2_correctness_report.md` | Markdown | Describes earlier state where production Hadoop code was absent; now conflicts with merged source tree unless dated as historical handoff |
| `report/phase3_member2_interface_checklist.md` | Markdown | Member 2 interface handoff |
| `report/phase3_member4_streaming.md`, `.docx` | Markdown/DOCX | Local Streaming measurements and limitations |
| `docs/phase3/consistency_replication.md`, `hadoop_environment.md` | Markdown | HDFS/recovery observations and setup |
| `docs/phase3/PHASE3_TECHNICAL_REVIEW.md`, `PHASE3_REVIEW_EVIDENCE.md` | Prior audits | Earlier scoped Phase 3 audit; not authoritative assignment source |
| `docs/FINAL_PROJECT_REQUIREMENTS_AUDIT.md`, `FINAL_EVIDENCE_INVENTORY.md` | Prior audit outputs | Previous project-wide audit; inspected as context only, not evidence of project execution |
| `SW401_Phase2_Team_Implementation_Guide_Team_Ready.docx`, `SW401_Phase3_Four_Member_Implementation_Guide_UPDATED.docx` | DOCX team plans | Not official handout |

## Files not inspected or inaccessible

- Official SW401 Course Project Description PDF: not found under repository; no accessible external supplied-PDF location was identified.
- Video/presentation artifacts: no `.mp4` or `.pptx` found in repository inventory. This says nothing about material stored externally.
- Every generated chart listed above was not individually opened; associated source data and report claims were inspected.
- Some old timestamped raw run logs, all large CSV rows, and every individual diagnostic log were not fully line-by-line opened; run summaries, relevant logs and reports were inspected. No claim is made that every row of every file was manually read.
- Current Hadoop/YARN cluster state cannot be checked: `hadoop` and `hdfs` commands are absent and no service was started.
- Full dataset hash validation did not complete during prior review. Historical manifest values are recorded but not independently recomputed here.

## Final status totals

Across the project-wide matrix in the audit report (R00–R03, P1R1–P1R10, P2R1–P2R8, P3R1–P3R12), statuses are: **PASS – VERIFIED: 18; PARTIAL – INCOMPLETE: 13; MISSING – NO EVIDENCE: 3; NOT VERIFIABLE: 1; CONTRADICTED: 0.** A few rows deliberately use PASS for narrow claims (for example local Hadoop execution) while related broader requirements remain partial. Totals are row counts, not weighted grades.

## Current-state addendum — 2026-12-23

The rows above describe the 2026-12-22 audit run and must not be read as current test outcomes. Follow-up evidence now records: `python3 -m unittest tests.test_preprocessing` (5 passed) and `bash tests/run_tests.sh` (passed) in `evidence/verification/final_preprocessing_tests.log` and `evidence/verification/final_full_tests.log`; MPI P=1–4 regression success in `evidence/bonus/hadoop_streaming/final_mpi_regression.log`; Phase 3 build/pipeline and reference tests (2 and 7 passed) in the corresponding `final_*` logs; TCP loopback tests 3/3 in `final_tcp_regression.log`; original PageRank Hadoop integration 2/2 and top-k Hadoop integration 4/4 under LocalJobRunner in `final_hadoop_pagerank_regression.log` and `final_hadoop_topk_regression.log`. The top-k output is preserved in `topk_localjobrunner_verified.tsv`.

The repository now contains the integrated report and generated PDF. Both optional features are implemented and locally verified. No distributed full-graph Hadoop success or recovery is established; the historical failures remain relevant. `SW 401 – Course Project Description.pdf` is present but could not be previewed reliably, so official-brief compliance remains UNVERIFIED. The final presentation/demo remains unlocated. See `report/FINAL_EVIDENCE_INDEX.md` and `report/FINAL_REPORT_GAPS.md` for the current source-of-truth status.

Subsequent 2026-12-23 work added `src/threadpool/`, the OpenMP schedule sweep, gprof evidence, root-only graph loading and edge-balanced MPI partition distribution. New strong and nested weak MPI runs each have three verified repetitions at P=1/2/4/8. A same-one-update native rank exporter validates OpenMP and ThreadPool against Sequential; the MPI and historical Hadoop per-vertex checks use that same reference. New evidence is indexed in `report/FINAL_EVIDENCE_INDEX.md`. Phase 1 and Phase 2 PDF deliverables exist at 5 and 6 pages. The integrated PDF was regenerated from the latest Markdown at 16 pages and all 16 renderer previews were inspected; exact metadata and limitations are recorded in the evidence index. Docker is not integrated with this WSL distro, so no new cluster failure experiment was run.
