# SW401 Comprehensive Technical Audit

Audit date: 2026-12-22. Commit: `8f17d16` on `main`. The repository status before this audit contained four untracked prior-review files, including the previous two audit deliverables. Neither requested output path existed before creation. This audit adds only the two requested Markdown documents; no production source was edited. Lightweight test runners were executed as authorized. Those runners compiled binaries into ignored `build/` locations; Git status did not show those outputs.

## Verdict

**NOT READY – MAJOR ISSUES REMAIN.** The core Sequential/OpenMP and MPI code is substantial and has useful source-level and historical test evidence. The recorded Phase 2 summaries are transparent about single-host limits and skipped P=8 configurations. Hadoop’s source design handles global dangling mass through a full driver scan and passes local fixture/recorded correctness evidence. The strongest blockers are the absent authoritative SW401 assignment PDF, no integrated 6–8 page final report/presentation/demo artifact, no successful full-graph distributed Hadoop result, and no demonstrated full-graph failure recovery. During this audit, the Sequential suite passed, MPI tests were blocked by socket/PMIx initialization, and Phase 3 pipeline tests failed because required build binaries are missing.

## Executive summary

The codebase uses incoming-edge CSR in the native implementations and an outgoing adjacency row for Hadoop preparation. The equations are compatible: `d=.85`, uniform start, global dangling redistribution, and L1 convergence for iterative runs. The Phase 3 size comparison is intentionally one update, so it should not be conflated with the 29-iteration Phase 2 convergence runs. Duplicate edges and self-loops are preserved in the graph-building paths inspected; isolates within the declared N are represented when explicit N is supplied. A notable input robustness weakness exists in native graph loading: malformed or negative edge lines are silently skipped (`src/sequential/graph.cpp:27-54`), so a bad dataset can produce a plausible but incomplete graph without a diagnostic.

No critical mathematical defect was established in the inspected PageRank update paths. There are material reproducibility/test gaps and the result package does not meet final-submission completeness. Several valid limitations are acknowledged correctly: one-host MPI, memory-skipped P=8, LocalJobRunner Hadoop, incomplete full-graph failure recovery, and absent hardware cache counters.

## Project architecture assessment

Sequential stores incoming source IDs by destination in CSR (`src/sequential/graph.cpp:75-98`). Sequential and OpenMP pull updates per destination from previous ranks, avoiding edge-update races. MPI partitions destination rows, stores remote source IDs as unique ghosts, and exchanges ghost rank values; collective reductions provide global dangling mass/error. Hadoop preparation emits one state row per ID in `[0,N)`. The mapper emits one structure record per vertex and a contribution per edge; the combiner retains structure and sums contributions; the driver computes global dangling rank and passes it to every reducer.

## Phase 1 technical review

### Sequential

`Graph::LoadFromEdgeList` builds incoming CSR, counts source out-degree, and retains repeated edges (`graph.cpp:45-98`). IDs use `int`, with no explicit overflow guard before `max_node_id + 1`; LiveJournal IDs fit the documented bound. Existing graph size can preserve trailing isolates if the graph was constructed with N before loading. The parser skips blank/comment records and silently continues on malformed or negative records (`:27-54`); it also accepts a valid first two integers while ignoring trailing tokens. This is a concrete data-quality risk and deserves strict parse diagnostics or a validation gate.

`ComputePageRank` validates d/tolerance/iteration count, uniformly initializes ranks, sums dangling rank, computes incoming contributions, and uses global L1 change (`pagerank.cpp:22-80`). On convergence it returns `current`; at the iteration cap it returns the last computed `previous` vector after swap logic. Empty graph returns an empty result before parameter validation, which may be a deliberate convention but means invalid parameters on N=0 are not rejected. Accumulation is ordinary double summation, not compensated; expected errors at current graph scale are small but deterministic-order differences can affect the last bits.

### OpenMP

`pagerank_omp.cpp:45-50,54-75` uses reductions for dangling mass and L1 error. Each destination writes one `current[node]`; it reads only `previous`, so the pull loop is race-free. `nowait` is inside a parallel region with an implicit barrier at the end of the region before error reduction begins. The implementation therefore does not overlap an unsafe consumer. Scheduling is default implementation behavior (no explicit `schedule` clause); no scheduling strategy comparison was located. Tests compare results with Sequential and performance artifacts report 1/2/4/8 thread runs. No runtime race detector evidence was found.

## Phase 2 technical review

`partitioner.cpp:22-53` computes balanced contiguous ownership ranges and owner lookup, including N<P. `BuildPartition` extracts incoming destination rows and out-degrees and deduplicates ghost IDs while preserving repeated edges in CSR (`:55-96`). Tests inspect ownership, local rows, duplicates, self-loop and ghost metadata. MPI source validates communicator/partition alignment and checks MPI calls; its main design exchanges ghost rank requests/values and globally reduces convergence/dangling quantities. The Phase 2 test file includes edge cases and reference comparison. The test runner compiled but could not initialize MPI processes here (details below); historical reports describe runs on other environments.

The design loads the complete graph on every rank before partitioning, which increases memory with process count. Ownership by vertex count can be severely edge-imbalanced; report gives strong-scaling P=4 incoming edge range 16,342–6,710,864. Nonblocking calls expose overlap but timing evidence shows nearly equal blocking/nonblocking totals, not a consistent benefit. All scaling measurements are single-host WSL2; P=8 strong/weak skipped due memory guard.

## Phase 3 technical review

`src/hadoop/mapper.cpp:7-14` emits `target,C,rank/outdegree` per adjacency entry and `id,S,state` for every node. `reducer.cpp:6-16` requires a structure record and uses `(1-d+d*D)/N + d*incoming`. Driver `streaming.py:21-44,107-120` scans all previous output for global dangling mass and passes the same D to all reducers, avoiding the local-subtotal error. `combiner.cpp:5-9` retains the S record and aggregates C sums, an associative operation. Preparation creates all N rows and preserves edge multiplicity (`prepare.cpp:12-27`). Driver validation checks rank sum, contiguous IDs and state fingerprints and stops on global L1 change.

Run invocation has `subprocess.run(...check=True)` and fresh output directories, but cleanup is limited: prior output is intentionally retained and HDFS paths can accumulate. In HDFS mode the driver downloads full output per iteration for global checks, imposing full-state local storage and transfer costs. Historical successful size runs use LocalJobRunner, not YARN. The HDFS/YARN screenshot shows a mixture of completed successful and failed applications and a lost node; it cannot by itself prove a successful full graph job or successful recovery. The failure report says four full graph attempts failed/incomplete and only a tiny post-recovery fixture passed.

## Test quality and coverage

### Tests executed in this audit

| Command | Result | Detail |
|---|---|---|
| `bash tests/run_tests.sh` | PASS | Printed `All PageRank tests passed.` Exit 0. Exercises native PageRank tests; inspect `tests/test_pagerank.cpp` for graph and parameter coverage. |
| `bash tests/phase2/mpi_pagerank/run_tests.sh` | FAIL/BLOCKED | Compiled test and executable, then Open MPI failed `socket() ... errno=1`; PMIx listener could not start at P=1/2/3/4. CLI checks then failed because process output lacked expected keys. No MPI test case actually completed. |
| `python3 tests/phase3/streaming/test_pipeline.py` | FAIL/BLOCKED | 2 tests ran, both errored `FileNotFoundError` for `build/phase3/mapper`. Setup/build was not run because dependencies are absent and download/install was prohibited. |

The earlier `bash tests/phase3/data_validation/run_tests.sh` attempt is recorded in the prior review evidence: malformed-record test printed PASS, then the three large dataset scans made no further progress within 60 seconds and were interrupted. It was incomplete, not a pass. Hadoop LocalJobRunner `test_hadoop.py` was not run in this audit; `hadoop`/`hdfs` were absent and build dependencies unavailable. All commands and observed outputs are in the matrix document.

### Test design observations

`tests/test_pagerank.cpp` includes mathematical/reference cases, but tests that only compare parallel output to Sequential can share a defect if both implement the same wrong convention. Tiny hand-calculated expected outputs and edge cases reduce that risk. MPI tests include random seeded graphs, N<P, empty graph, max iteration cap, invalid parameters, ghost plan and reference comparison; however this audit could not execute MPI integration. Partition tests are strong for indexing/duplicate/ghost invariants. Hadoop pipeline tests include mapper/reducer/combiner paths, malformed records, multiple reducers/iterations and all-dangling early convergence; LocalJobRunner tests are skipped without setup, so no live run result from this audit. Dataset test verifies manifest bytes, edges, distinct IDs, max ID and SHA as well as sample-prefix identity, but full scan is expensive. The fixture expected values are hardcoded but independently documented and checked against the formula in the member report.

Potential test weakness: existing historic screenshot of `test_pipeline.py` shows only two tests and 0.043 seconds. It is not evidence of the separate `test_hadoop.py` multi-reducer integration tests or full-dataset test suite. Keep suite claims granular.

## Experiment and performance review

Raw files and summaries were inspected, but large experiment reruns were not performed. Phase 2 strong summary values recalculate: MPI P4 self speedup `1.348899261/0.860461556 = 1.56765`, efficiency `0.39191`; OpenMP P8 speedup `3.108791218/1.329650851 = 2.33805`, efficiency `0.29226`. Weak P4 efficiency `0.151206467/0.310310154 = 0.48728`. These match stored summary to rounding. Repetitions are three successful observations at measured configurations. P8 rows are explicitly skipped, not fabricated.

Ping-pong summary contains 1,000 samples per size. Reported median one-way latency is half median round-trip; effective bandwidth is based on message bytes and round-trip duration as coded. Small-size values are noisy/nonmonotonic and should be described as measured-environment observations. The repeated overlap data has 500 samples/mode at three sizes; blocking/nonblocking medians differ by only a few microseconds and do not support a general nonblocking speedup.

Phase 3 `comparison.csv` reports one run per model/dataset and distinguishes solver vs job scope. Reported Hadoop times are 47.450664/160.377754/276.619026 seconds for local jobs. Validation CSV has rank sums near one and maximum errors `2.3716922523120409e-20`, `1.2536087619363645e-18`, and `1.089623183347932e-17`. These agree with the runtime screenshot/report and do not represent distributed Hadoop performance. Combiner fixture counters show map 16 in both modes, combine 0→0 vs 16→13, reduce input 16→13, shuffle bytes 469→389 (80 fewer, 17.1%). One pair supports reduced local shuffle bytes, not robust wall-time improvement.

Memory profile summaries show time/RSS only (`profiler=time`); cache counters are blank. Locality/false-sharing/synchronization files are standalone microbenchmarks and should not be presented as hardware counter profiling of PageRank.

## Screenshot and evidence review

Opened individually: `report/phase3/screenshots/combiner.png` (readable counters), `jobs.png` (five completed local job names and seven fixture output ranks), `runtime.png` (three sizes/four implementations), `validation.png` (two pipeline tests and three validation rows), `results/phase3/hdfs/screenshots/datanode_information.png` (three in-service nodes, Hadoop 3.4.2 and block counts visible), `directory.png` (three uploaded data files, replication 2, 128 MiB block size), and `results/phase3/failure/screenshots/hadoop.png` (three YARN applications: two succeeded, one failed; one lost node). These support their narrow visible claims. They do not establish a successful full-graph distributed job or full-graph post-failure correctness. All individual screenshot descriptions and path-level evidence are in the matrix.

Phase 2 plots and architecture diagram are present and linked from report; their numerical support is raw/summary CSV. The prior inventory lists all plot paths. This audit did not open every generated plot individually; the chart groups were checked by filenames and their report/source CSV correspondence, and this limitation is explicit in the matrix.

## Documentation and report review

The Phase 2 final report is a detailed phase report, not an all-phase final submission. Phase 3 member Markdown/DOCX matches local runtime scope and cautions against distributed speedup claims. `docs/phase3/consistency_replication.md` accurately acknowledges failed full graph jobs and missing replication time series. The previous two audit documents correctly called out missing course PDF and integrated deliverables; they were not used as authoritative assignment sources.

Important cross-document issue: `report/phase3_member2_correctness_report.md` describes a checkout where production mapper/reducer/driver/combiner were absent and says those tests were blocked. Later merged source and Member 4 evidence show those implementations exist. Treat Member 2’s document as a dated handoff snapshot, not current project status; reconcile/update it in the final report so it does not contradict the integrated repository. The official assignment PDF itself remains unavailable.

## Cross-phase consistency and discrepancies

1. **Correct scope distinction:** Phase 2 convergence experiments use `d=.85`, L1 tolerance `1e-6`, max 100; Phase 3 performance comparison explicitly performs one iteration. Do not compare their runtimes as equal tasks.
2. **Execution environment distinction:** Phase 2 scaling is WSL2/Open MPI single-host; ping-pong/overlap is documented as shared Codespaces; Phase 3 size results are Hadoop 3.4.2 LocalJobRunner on a workstation. They are not one controlled platform comparison.
3. **Performance boundaries:** Native values are solver timer; Hadoop includes JVM launch/job shuffle/write but excludes conversion/input inspection/result verification. The report explicitly says not a speedup comparison.
4. **Member 2 dated report conflict:** says production Hadoop code absent, while current `src/hadoop` and scripts are present. Reconcile as historical point-in-time status.
5. **Data parser strictness:** Phase 3 validation rejects malformed lines, while native `Graph::LoadFromEdgeList` silently skips malformed/negative lines and ignores trailing fields; this may create cross-implementation graph mismatch on bad input.
6. **Hadoop job evidence:** UI screenshot includes successful and failed jobs but no visible graph size/output validation. Use CSV/logs for local correctness and failure report for failed full-graph cluster attempts.
7. **Dataset logical N:** manifest uses max-ID-plus-one (4,847,571) and data contract documents this. Trailing isolates with IDs above max endpoint cannot be inferred; project convention defines N from max endpoint. Explicit N in Hadoop preparation preserves in-range isolates.
8. **P=8 scaling:** weak dataset exists but no MPI runtime result. Any plot/report should leave it blank/skip, as current summary does.

## Technical bugs, claims and limitations

No confirmed core PageRank formula bug identified in inspected native or Hadoop code. Concrete concerns: silent input record loss in native graph parsing (`src/sequential/graph.cpp:45-54`); weak validation of overflow-sized vertex IDs before native vector allocation; and MPI exception handling across ranks can be hazardous if only one rank throws after collective setup, though source has validation and the test suite attempts synchronized invalid calls. Avoid labeling these as confirmed runtime failures without additional evidence.

Unsupported claims to avoid: multi-node MPI; distributed Hadoop performance; robust runtime improvement from combiner; cache misses measured by `perf`; successful full-graph failure recovery; P=8 scaling performance; and final submission readiness absent integrated deliverables.

## Submission readiness and prioritized recommendations

1. Obtain official course PDF, extract exact requirements and map deliverables against it.
2. Create integrated 6–8 page final report, final slides, and required live/recorded demo; reconcile old member report contradictions and cite evidence accurately.
3. Complete requested full-graph distributed Hadoop execution and controlled recovery only if required/feasible; otherwise state clearly that only local runs and HDFS observations were demonstrated.
4. Tighten native parsing or document/validate preprocessing guarantees so malformed input cannot silently change graph semantics.
5. Re-run Phase 3 build/test on a provisioned environment and complete dataset validation; preserve exact command/output/versions. MPI run needs a permitted runtime environment with working PMIx/socket initialization.
6. Keep limitations prominent: P8 skipped, single-host MPI, cache counters unavailable, LocalJobRunner, one-run Phase 3 timing, timing boundary differences and single-pair combiner result.

## Current-state follow-up — 2026-12-23

This audit is a 2026-12-22 snapshot; its statement that fresh MPI/Phase 3/Hadoop tests were blocked describes that run only. Follow-up logs now document successful regression runs: core PageRank/preprocessing, MPI P=1–4, Phase 3 build/pipeline (2 tests), Phase 3 reference (7 tests), TCP loopback (3 tests), original PageRank Hadoop LocalJobRunner (2 tests), and top-k Hadoop LocalJobRunner (4 tests). See `evidence/bonus/hadoop_streaming/final_core_regression.log`, `final_mpi_regression.log`, `final_pipeline_regression.log`, `final_reference_tests.log`, `final_tcp_regression.log`, `final_hadoop_pagerank_regression.log`, and `final_hadoop_topk_regression.log`; preprocessing-focused and wrapper-suite logs are under `evidence/verification/`.

Hadoop tests used project-local Hadoop Streaming 3.4.2 artifacts with verified hashes and Java 17.0.9; `evidence/bonus/hadoop_streaming/environment_verified.txt` records provenance. They establish LocalJobRunner behavior only. The Hadoop CLI/distributed cluster tests were not run, and no successful full-graph distributed PageRank run or full-graph failure recovery is established. Both optional bonuses are implemented: TCP service 3/3 loopback tests and top-k 4/4 tests plus actual fixture output. Current final report, evidence index, and gaps status are in `report/FINAL_INTEGRATED_REPORT.md`, `report/FINAL_EVIDENCE_INDEX.md`, and `report/FINAL_REPORT_GAPS.md`.

The official course PDF is now present at repository root, but could not be previewed reliably; compliance remains unverified. At the time of this audit addendum, an earlier integrated PDF existed at 15 pages. No final presentation/deck/recording was located.

### Implementation and experiments added after the audit

- `src/threadpool/` adds a persistent C++17 worker pool and PageRank; 100 MiB converged runs are under `results/threadpool/20261222T231316Z/`.
- OpenMP now supports static, dynamic and guided runtime schedules with positive chunks. `results/openmp_scheduling/combined_100mb_three_runs/` has 3+ runs for each schedule/chunk case.
- `perf` was unavailable. `results/memory/gprof/20261223/` records a 100 MiB gprof run; gprof does not report cache misses.
- MPI rank 0 now loads the graph and distributes edge-balanced contiguous destination partitions. New three-run strong/weak P=1/2/4/8 measurements are in `results/phase2/scaling/edgebalanced_100mb_20261223/` and `results/phase2/scaling/weak_edgebalanced_20261223/`.
- The one-update native exporter checks OpenMP and ThreadPool per-vertex vectors against Sequential; MPI `--verify` and historical Hadoop validation use the same Sequential reference. Summary is `results/phase3/runtime/crossmodel_100mb/validation_summary.csv`.
- Phase 1 and Phase 2 PDFs were regenerated at 5 and 6 pages. The integrated PDF was subsequently regenerated at 16 pages from the latest Markdown; all 16 renderer previews were inspected. WSL Docker integration is unavailable, so no new distributed Hadoop/failure experiment was run.
