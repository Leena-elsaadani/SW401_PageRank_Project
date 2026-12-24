# SW401 Final Project Requirements Audit

Audit date: 2026-12-22. Repository: `main` at `8f17d16`, initially clean apart from two untracked Phase 3 review documents created in the preceding authorized review. This audit created only this file and `docs/FINAL_EVIDENCE_INVENTORY.md`.

> **Update (2026-12-23):** This is a historical audit snapshot. Subsequent work added the C++17 thread-pool model, OpenMP scheduling sweep, edge-balanced root-distributed MPI partitions and P=8 strong/weak measurements, and refreshed report PDFs. The official brief is present but its original pages remain unverified visually. Current status is recorded in the addendum at the end of this file and in `report/FINAL_REPORT_GAPS.md`.

## Verdict

**NOT READY – MAJOR ISSUES REMAIN.** The repository contains substantial implementation and experiment evidence for Sequential/OpenMP, MPI, and local Hadoop Streaming. Phase 2 scaling data and communication experiments are comparatively well documented and honest about single-host limits. Phase 3 includes successful LocalJobRunner size comparisons, fixture checks, HDFS upload/replication records, and a failure/recovery report. However, the complete official course PDF is absent, there is no final 6–8 page all-phase report, presentation, or recording, and no successful distributed full-graph Hadoop result is documented. Phase 2 P=8 scaling was skipped. Independent reproduction here was not attempted for expensive experiments; the documented historic evidence is evaluated on its own terms.

This verdict and the requirement matrix below describe the 2026-12-22 audit snapshot. The official brief is now present in the workspace, but its pages still could not be visually inspected. Current status follows in the addendum at the end of this file.

## Scope and assignment baseline

The official SW401 course project description PDF was not found in the accessible repository. The Phase 2 and Phase 3 DOCX guides describe themselves as implementation plans and explicitly defer to the official handout. Therefore the matrix below covers requirements named in the user-supplied task and the guides, but exact official wording, grading weights, and any unlisted requirements remain **NOT VERIFIABLE** until the official PDF is supplied. There is a Phase 2 report PDF, but that is a student report, not the official assignment.

## Executive summary

- **Phase 1:** Sequential and OpenMP implementations, tests, repeated thread benchmarks, and standalone memory/locality/synchronization experiments exist. OpenMP 1/2/4/8 evidence is present. Hardware cache-counter profiling is not established: profile summaries show `profiler=time` and blank cache/cycle columns; the report acknowledges no `perf`. Scheduling strategies are not compared.
- **Phase 2:** MPI implementation uses partitioning, point-to-point/collective operations, nonblocking ghost exchange and overlapped local computation. Three-repeat strong/weak scaling data exists at P=1/2/4; P=8 is explicitly skipped for memory limits. Ping-pong and blocking/nonblocking experiments have raw records and repeated medians. The work is single-host, not multi-node. Weak-scaling P=8 dataset exists but its result is absent.
- **Phase 3:** Mapper/reducer/driver source and tests exist. Driver supplies globally summed dangling mass; the code does not use reducer-local dangling subtotals. Fixture and local size comparison artifacts exist. Hadoop comparison is LocalJobRunner and one observation per size, not distributed YARN. HDFS UI screenshots, fsck text and an 8-block replication-factor change are present. Four failed/incomplete full-graph attempts and a recovered tiny fixture are documented; this is not successful full-graph recovery.
- **Submission package:** `report/phase2/phase2_final_report.pdf` is a Phase 2 report. The Phase 3 member report is not a final all-phase report. No presentation or demo recording was found. Thus the required final deliverables are incomplete.

## Requirement-by-requirement compliance matrix

Statuses use the requested scale. “PASS – VERIFIED” means direct repository evidence supports the scoped requirement; it does not imply that the absent official PDF has been checked.

| ID | Requirement | Evidence and what it demonstrates | Status | Unproven / action |
|---|---|---|---|---|
| A1 | Use/document an appropriate sufficiently large directed graph | `data/README.md`; manifest; raw/clean files; 4,847,571 logical IDs and 68,993,773 cleaned edges | PASS – VERIFIED | Official size criterion cannot be checked without brief |
| A2 | Explain and reproduce preprocessing; report source, sizes/counts, samples | `preprocessing/preprocess.py`, `data/README.md`, `data/phase3/README.md`, manifest | PASS – VERIFIED | Dataset validation suite timed out in prior review; recompute hashes/counts to close independent check |
| A3 | Preserve graph semantics and malformed/duplicate behavior consistently | Phase 3 fixture/test; source parsers; documentation | PARTIAL – INCOMPLETE | Native and Hadoop policies should be cross-checked through the same edge-case corpus; complete data test |
| A4 | Sequential PageRank baseline correct, documented, dangling mass and convergence | `src/sequential/*`, `tests/test_pagerank.cpp`, recorded cross-model validation | PASS – VERIFIED | Full official parameter expectations unavailable |
| A5 | Genuine OpenMP implementation, safe synchronization and Sequential parity | `src/openmp/*`, tests, benchmark result verification | PASS – VERIFIED | Full race tooling unavailable; code/test report documents output agreement |
| A6 | OpenMP 1,2,4,8 performance, >=3 runs and correct derived measures | `results/benchmark_validation/*`, `results/performance/*`, `benchmarks/run_performance.py` and summaries | PASS – VERIFIED | Reports should foreground workload/run/environment scope |
| A7 | Discuss Amdahl/Gustafson/serial fraction without unsupported numbers | `report/performance_evaluation.md:121-132`; invalid Karp–Flatt estimates explicitly rejected | PASS – VERIFIED | Full 100MB/500MB charts do not replace a valid calibration |
| A8 | Cache-sensitive/memory hierarchy study | `results/memory/*`, `plots/memory/*`, `report/member4_memory_analysis.md` | PASS – VERIFIED | These are standalone microbenchmarks, not full PageRank hardware attribution |
| A9 | Profiling/cache misses and locality discussion | Profile summaries and memory report | PARTIAL – INCOMPLETE | `/usr/bin/time` evidence exists; cache references/misses/cycles are blank and `perf` unavailable. Do not claim hardware cache profiling |
| A10 | Compare OpenMP scheduling strategies if required/claimed | OpenMP source uses fixed static loop; no schedule experiment located | MISSING – NO EVIDENCE | Check official brief; run comparison only if required |
| B1 | MPI graph partitioning/decomposition | `src/mpi/partitioning/*`, tests, `report/phase2/phase2_final_report.md` | PASS – VERIFIED | Each rank loads whole graph before partition; resource/integration limitation stated |
| B2 | Point-to-point and collective MPI communication | MPI source, tests, Phase 2 report | PASS – VERIFIED | Distributed multi-node topology not demonstrated |
| B3 | Nonblocking communication and overlap | MPI source plus `results/phase2/communication/overlap_repeat.csv` (500 samples/mode at three payloads) | PASS – VERIFIED | Medians show near equality; no consistent performance gain established |
| B4 | Ping-pong latency/bandwidth vs message size | `benchmarks/phase2/communication/ping_pong.cpp`; raw/summary CSV and plots | PASS – VERIFIED | Single-host/shared environment limits generalization |
| B5 | Strong scaling at 1,2,4,8 processes | Strong summary and raw CSV | PARTIAL – INCOMPLETE | P=8 skipped by recorded memory guard; no result |
| B6 | Weak scaling with approximately fixed work/process | Weak raw/summary and generated data | PARTIAL – INCOMPLETE | P=1/2/4 completed; P=8 skipped. Nested induced-prefix datasets filter boundary edges and per-rank vertex work changes |
| B7 | Repeat runs, medians, correctness and speedup/efficiency calculations | Raw three-run data, generated summary and report | PASS – VERIFIED | Values recalculate consistently, see calculations below |
| B8 | Compare MPI/OpenMP/Sequential and document hardware | Phase 2 report, manifests and summaries | PASS – VERIFIED | Single WSL2 host, no multi-node claim; communication microbenchmark ran elsewhere |
| C1 | C++ Hadoop Streaming mapper/reducer and compatible interface | `src/hadoop/mapper.cpp`, `reducer.cpp`, shared parsers and tests | PASS – VERIFIED | This verifies source/interface and local results, not distributed deployment |
| C2 | Global dangling mass correctly supplied to all reducers | `scripts/phase3/streaming.py:21-44,107-120`; reducer args | PASS – VERIFIED | Driver transfers/scans full state each iteration |
| C3 | Iteration/convergence, structure preservation, graph edge cases | driver, fixture tests, expected rank output | PASS – VERIFIED | Recorded tests/results exist; not rerun in current environment |
| C4 | Successful Hadoop execution and identifiable output | Local job logs/summaries, screenshot `report/phase3/screenshots/jobs.png` | PARTIAL – INCOMPLETE | Actual Hadoop execution is LocalJobRunner. No successful full graph YARN evidence |
| C5 | Correctness comparison on three sizes | `results/phase3/runtime/hadoop_validation.csv`, screenshot and runtime report | PASS – VERIFIED | Recorded per-vertex errors are very small; historical values not reproduced here |
| C6 | HDFS upload, fsck, blocks, DataNodes, replication change | HDFS screenshot/text evidence and replication CSV | PASS – VERIFIED | Screenshot proves UI state; not a successful distributed PageRank computation |
| C7 | Three-size Serial/OpenMP/MPI/Hadoop timing comparison | `results/phase3/runtime/comparison.csv`, report and screenshot | PARTIAL – INCOMPLETE | Hadoop LocalJobRunner only; one timing observation/size; native solver vs Hadoop job timing scopes differ |
| C8 | Combiner safe and measured with/without | `src/hadoop/combiner.cpp`, counters CSV, screenshot | PASS – VERIFIED | Reduction of 80 bytes/17.1% on tiny local fixture demonstrated. One run per mode cannot show runtime gain |
| C9 | Failure experiment with failure/retry/recovery and correct output | `results/phase3/failure/FAILURE_REPORT.md`, logs, screenshot, tiny post-recovery CSV | PARTIAL – INCOMPLETE | Failure occurred; full-graph jobs failed/incomplete, no recovered full-graph correctness; only tiny post-recovery pass |
| C10 | HDFS/pipeline consistency and replication discussion | `docs/phase3/consistency_replication.md` | PARTIAL – INCOMPLETE | Covers close/hflush visibility, immutable iteration outputs and task commit; stale-replica/stronger guarantee costs should be made more explicit |
| D1 | Complete 6–8 page final report covering all phases, cross-model table, combiner, failure, limitations, reflection | Phase 2 PDF and Phase 3 member report exist | MISSING – NO EVIDENCE | No integrated final report located; produce required length/content and verify pagination |
| D2 | Final presentation and live/recorded demo | No PPTX/video found; `report/phase2/demo_two_minutes.md` is a preparation note | MISSING – NO EVIDENCE | Produce presentation and deliver/record demo as the brief requires |
| D3 | Repository, scripts, tests, reproducibility instructions | README, scripts, sources, tests, data docs | PARTIAL – INCOMPLETE | Official PDF absent; data suite did not finish in prior review; local Hadoop dependencies require setup/download |

## Phase 1 assessment

Sequential and OpenMP sources, a shared test suite and benchmark outputs are present. Full benchmark directories include raw runs and generated reports/plots, and summaries show repeated measurements across 1/2/4/8 OpenMP threads. OpenMP results are checked against Serial. Standalone CSR ordering, false-sharing and synchronization experiments have three trials and summaries. Profiling entries use `/usr/bin/time`; cache miss/cycle fields in `results/memory/profiles/memory_summary.csv` are blank. The memory report acknowledges no `perf` and does not claim cache counters. No OpenMP scheduling-strategy experiment is present. Phase 1 is technically substantial; the final report must synthesize it and distinguish standalone microbenchmarks from PageRank performance.

## Phase 2 assessment

MPI partitions destination ownership and establishes ghost exchange; implementation documentation describes `MPI_Irecv`/`MPI_Isend`, wait and reductions. Strong-scaling data uses 3 successful measured repetitions at 1/2/4 processes, with 8 skipped because of RAM. Weak scaling similarly has 1/2/4, with 8 skipped. Raw and generated summaries make omissions visible. Ping-pong records 1,000 samples per message size. Repeated overlap records 500 samples per mode for 16, 64 and 256 KiB. Report correctly says the medians are close and do not establish a consistent nonblocking speed gain.

Independent formula checks from stored summaries: strong MPI self speedup P=4 = 1.348899261/0.860461556 = 1.56765; efficiency = 1.56765/4 = 0.39191, matching summary. Strong OpenMP P=8 = 3.108791218/1.329650851 = 2.33805; efficiency = 0.29226, matching summary. Weak efficiency P=4 = 0.15120646699999996/0.310310154 = 0.48728, matching summary. All are solver-time quantities, not end-to-end speedups. Phase 2 is well evidenced for a single host but does not satisfy a claim of multi-node scaling or P=8 measured results.

## Phase 3 assessment

Source inspection supports a sound one-iteration update and optional repeated jobs. The driver globally scans prior state to compute dangling rank; every reducer receives N and mass. Mapper emits per-edge shares and a structure record, preserving duplicate edge multiplicity and self-loops. The combiner preserves structure and sums contributions. LocalJobRunner screenshot/log evidence establishes successful local fixture and three-size runs; `report/phase3_member4_streaming.md` explicitly identifies LocalJobRunner and timing-boundary differences. Three-size errors in `hadoop_validation.csv` range from `2.37e-20` to `1.09e-17`. Runtime comparison is not a distributed Hadoop speedup study.

HDFS directory screenshot displays all three files, replication 2, 128 MiB block size. DataNode screenshot shows three nodes in service at the captured point. `replication_experiment.csv` records 8 blocks, average factor 2.0 to 3.0, zero under-replicated in both recorded states. Failure report explicitly records four full-graph attempts that failed or became unavailable. `results/phase3/failure/screenshots/hadoop.png` visually shows three YARN applications: two succeeded and one failed, with one lost node. The screenshot itself does not identify graph size or prove that a failed full-graph job recovered; report says latest full graph failed and only a seven-vertex post-recovery run succeeded. Do not promote this to full-graph fault recovery.

## Cross-phase correctness and performance consistency

The documented common convention is directed outgoing edges, `d=.85`, uniform initialization, global dangling mass and L1 convergence. Phase 3 comparison is deliberately one iteration; phase 2 iterative scaling uses tolerance `1e-6`, max 100, and reports iteration counts. These scopes must be kept distinct. Manifest reports 4,847,571 vertices for each prefix and full cleaned data; the prefixes differ in edge count and are exact cleaned-list prefixes.

Phase 3 runtime CSV and screenshot match. Hadoop rank-sum/error values match the report and validation screenshot. Phase 2 CSV summaries recalculate correctly. Potential inconsistency: Phase 2 report identifies WSL2/Open MPI environment while communication evidence is separately in a shared Codespaces setup; report does disclose this. Phase 3 member report identifies workstation/LocalJobRunner; Hadoop runtime cannot be compared as distributed throughput. Phase 2 scaling generated manifest contains pending statuses despite raw successful configurations; report mentions this bookkeeping issue. Some benchmark pilot/validation runs have multiple timestamped variants; final report should identify which run is canonical rather than combining them.

## Final report and presentation assessment

`report/phase2/phase2_final_report.pdf` is the Phase 2 report, not a final complete project report. `report/phase3_member4_streaming.docx`/`.md` document Member 4’s Phase 3 experiments; member correctness and memory reports are also separate. The final 6–8 page integrated report is missing. A Phase 2 demo script is not a recording. No presentation deck or demo video file was found. The PDF is present and readable as a report artifact, but its exact page count was not available from `pdfinfo` (command unavailable); this does not affect the missing integrated-report finding.

## Critical issues

1. **Submission deliverable gap:** no integrated 6–8 page all-phase final report, presentation deck, or demo recording found.
2. **Distributed Hadoop evidence gap:** successful Hadoop runs are LocalJobRunner. HDFS/YARN screenshots and attempted jobs exist, but no successful full-graph distributed run.
3. **Failure recovery gap:** actual failure is documented, but no successful full-graph completion/correctness after failure; only tiny fixture recovered.
4. **Official requirements unavailable:** authoritative course PDF is not present, preventing exact requirement and grading verification.

## Minor issues

- P=8 MPI strong/weak scaling skipped by memory guard, though transparently reported.
- Phase 1 cache hardware counters unavailable; profiling fallback records time/RSS/faults, not cache misses.
- No OpenMP scheduling comparison evidence.
- Hadoop three-size numbers are one-run local job timings with different timing boundaries from native solver times.
- Combiner reduced local fixture shuffle bytes, but runtime evidence is one paired observation.
- HDFS stale replica and stronger consistency cost discussion could be expanded.
- Some redundant timestamped tiny-graph benchmark/plot directories and pending scaling manifest status complicate canonical evidence selection.

## Exact corrections and prioritized final submission checklist

1. Obtain the official course description PDF and verify this matrix against exact wording and deliverables.
2. Write one integrated 6–8 page report covering dataset/preprocessing, all three phases, cross-model table, combiner, failure experiment, at least two MapReduce limitations, lessons/reflection, and explicit environment/scope limits.
3. Produce final presentation and required live or recorded demonstration; ensure claims match evidence and show successful/failed states accurately.
4. Report Phase 3 as local Hadoop performance plus HDFS configuration/failure observations; do not claim distributed full-graph performance or successful full-graph recovery. If the course requires those, execute and archive them on an adequately provisioned cluster.
5. Complete the Phase 1 dataset validation command to a clean exit; preserve output and independently confirm manifest hashes/counts.
6. In final performance discussion, state P=8 scaling was skipped, cache counters unavailable, and comparisons have different timing boundaries; do not infer multi-node behavior.
7. Check final package paths, figure/table references, page count, command reproducibility, and evidence IDs against the inventory.

## Current-state update — 2026-12-23

This audit's matrix and verdict above are a 2026-12-22 snapshot. Current changes add a C++17 thread pool; an OpenMP static/dynamic/guided sweep at 4 chunks; gprof profiling; rank-0 MPI graph loading with contiguous edge-balanced partition distribution; verified 100 MiB strong and nested weak MPI runs at P=1/2/4/8; and a same-one-update native cross-model exporter. Phase 1 and Phase 2 PDFs were regenerated at 5 and 6 pages. The integrated PDF remains due for regeneration after final Markdown updates.

The latest core wrapper suite passed and its log is `evidence/verification/task_gaps_20261223/phase1_preprocessing.log`. MPI's 13/13 tests and CLI checks passed at P=1/2/3/4; saved log is `evidence/verification/task_gaps_20261223/mpi_regression.log`. New 100 MiB strong and weak runs each have three verified repetitions at P=1/2/4/8. Both optional bonuses remain implemented; their 3/3 and 4/4 local test evidence is in existing logs/screenshots. See `report/FINAL_EVIDENCE_INDEX.md` for exact paths.

The official PDF is present but could not be previewed reliably; official compliance remains UNVERIFIED. Docker is not integrated with this WSL distro, so no new real-cluster experiment ran. Historical evidence still establishes neither successful full-graph distributed Hadoop execution nor full-graph post-failure correctness. Videos/deck remain team-only work. The dated rows above remain historical and must not be read as the current P=8 or local-test verdict.
