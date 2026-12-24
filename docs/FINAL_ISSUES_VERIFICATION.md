# SW401 Final Issues Verification

Verification date: 2026-12-22. Repository root: `/home/leena-wsl/SW401_Project`; branch `main`, HEAD `8f17d16`. This is an investigation only. The destination did not exist before this run. Only this Markdown file was added; source, tests, reports and evidence were not edited. The test runners previously invoked by the audit compile to ignored build paths; no such files appeared in the tracked/untracked status report at the start of this investigation.

## 1. Executive verdict

**NOT READY — MAJOR ISSUES REMAIN.** The previous finding about silent native parser behavior is confirmed as a robustness weakness, but not a demonstrated defect in current cleaned data: the checked-in preprocessing result table says zero invalid records, and the manifest records the expected full edge count/hash; this investigation did not rescan the 1 GB dataset. More importantly, the preprocessing script itself accepts negative integer endpoints as “valid,” so the README’s “invalid records: 0” does not independently prove nonnegative IDs. The MPI test failure is an environment launch blocker after successful compilation, not evidence of an MPI algorithm failure. The Phase 3 test errors are a build-order issue: the documented build script exists and C++ sources pass syntax-only checks, but the pipeline test assumes binaries already exist. Historical LocalJobRunner and HDFS evidence is real and useful, but does not prove successful distributed full-graph execution or successful full-graph recovery. The official assignment PDF and integrated report/presentation/demo remain unavailable in this repository, so full assignment compliance cannot be certified.

## 2. Issue verification matrix

| ID | Reported issue | Independent finding | Evidence inspected | Classification | Severity | Recommended action |
|---|---|---|---|---|---|---|
| I1 | Native loader silently skips malformed/negative records | Confirmed: failed extraction and negative IDs `continue` without log/count; valid first two fields with trailing tokens are accepted. Preprocessor is stricter on field count/numeric conversion, but accepts negative integers. Current cleaned data is not proven affected; historical expected invalid count is zero, while complete validation was not rerun. | `src/sequential/graph.cpp:27-54`; `preprocessing/preprocess.py:20-45`; `data/README.md:106-123`; `data/phase3/README.md:16-20`; manifest row | PARTIALLY CONFIRMED | Medium | Treat strict preprocessing/validation as the gate; establish zero negative/noncanonical records via completed validation or source evidence. Do not attribute existing result corruption absent data evidence. |
| I2 | Native and OpenMP/MPI use different parsers | OpenMP and MPI main paths load a `sw401::sequential::Graph`, so they share the native loader. Hadoop has a separate strict TSV parser after preparation. | `src/openmp/main.cpp:57-60`; `src/mpi/pagerank/main.cpp`; `src/sequential/graph.cpp`; `src/hadoop/records.h` | NOT REPRODUCED (distinct parser allegation) | Medium | Keep native input validation and Hadoop prepared format documented consistently. |
| I3 | Graph semantic inconsistency across implementations | No confirmed mismatch for prepared/valid edge-list inputs: directed edges, duplicates and loops are preserved; all native algorithms use same graph; Hadoop emits per listed edge. N is inferred max+1 natively but explicitly supplied to Hadoop preparation. | `graph.cpp:74-98`; `prepare.cpp:9-27`; PageRank code; data contract | NOT REPRODUCED for valid current format | Medium | Clearly state max-ID-plus-one convention and inability to infer trailing isolates above max endpoint. |
| I4 | MPI tests cannot execute because `opal_ifinit`/PMIx socket failure | Reproduced from previous audit evidence, with test runner recompiling. Current command failed at MPI process startup before case output. No `OMPI_*`, `PMI*`, `PMIX*`, `UCX*`, `PRTE*` environment variables were set in the probe. Open MPI 4.1.6, `/usr/bin/mpicxx`. | Runner output; `tests/phase2/mpi_pagerank/run_tests.sh:24-58`; `mpirun --version`; env probe | ENVIRONMENT BLOCKER | High (verification) | Run unchanged suite in supported MPI environment; do not infer implementation failure from this host’s socket denial. |
| I5 | MPI test suite failure was an algorithm failure | Not established. Both binaries compiled; failure was PMIx/launcher initialization at P=1, then CLI contract lacked output because child process never started. | Test output and runner lines 43-84 | NOT REPRODUCED (algorithm defect) | High | Report as blocked launch, rerun elsewhere. |
| I6 | Phase 3 mapper binary missing, tests fail | Confirmed missing local artifact/build-order issue. `scripts/phase3/build_streaming.sh` builds mapper/combiner/reducer/prepare; test directly invokes `build/phase3/mapper` and does not build it. Setup script downloads dependencies, but C++ task build itself is separate. Four task sources passed `g++ -fsyntax-only`. | Build script lines 1-7; pipeline test lines 10-15 and 22-48; current `ls`; syntax-only command | ALREADY RESOLVED as source/build availability; local test remains unexecuted | Medium | Execute documented C++ build then pipeline tests when allowed; do not state they passed yet. |
| I7 | Hadoop integration test availability | `test_hadoop.py` requires local Hadoop jars/JDK and compiled tasks; no binaries, `hadoop`, or `hdfs` found. Setup script downloads packages and was not run. | `tests/phase3/streaming/test_hadoop.py`; `scripts/phase3/setup_local.sh`; PATH probes | ENVIRONMENT BLOCKER | High | Run documented setup/build/test in a provisioned environment and preserve output. |
| I8 | Dataset validation did not finish | Prior run reached the full manifest scan and was interrupted after >60s; no completion result. This investigation used historical manifest/docs and did not scan the dataset. Implementation is a deliberate full byte/hash/count scan with 10MB bitmaps and three large files/prefix checks; it is inherently I/O-heavy, not demonstrably stuck or buggy. | `tests/phase3/data_validation/test_data_validation.py:26-56,99-143`; previous audit evidence; manifest | ENVIRONMENT/RESOURCE LIMITATION | Medium | Run once in a provisioned environment and retain complete test output. |
| I9 | Dataset checksums/counts may be unverified | Historical manifest and benchmark metadata agree on full edge count/hash values; data README lists 68,993,773 and 1,011,604,076 bytes; current files exist at listed byte sizes from inventory. No fresh complete hash/count calculation performed. | `dataset_manifest.csv`; `data/README.md:106-123`; benchmark metadata | PARTIALLY CONFIRMED | Medium | Keep them labeled as recorded validation until fresh scan completes. |
| I10 | HDFS/YARN evidence may overstate success | Screenshots show HDFS files/replication and a YARN page with two successful and one failed applications; failure report says full graph attempts did not complete and tiny post-recovery test passed. No contradiction if scoped correctly. | HDFS screenshots and files; `FAILURE_REPORT.md`; YARN screenshot | NOT REPRODUCED (overclaim avoided in reports) | High | Preserve explicit local/full-graph distinction in final report. |
| I11 | Phase 3 correctness or global dangling mass wrong | No source-level issue found. Driver computes global dangling mass over all previous node records and passes it as reducer argument; output structure and rank sum are checked; historical per-vertex comparisons exist for three sizes. | `streaming.py:21-44,107-126`; `reducer.cpp:6-16`; `hadoop_validation.csv` | NOT REPRODUCED | High | Reproduce on built local Hadoop and distributed cluster if claiming YARN correctness. |
| I12 | Combiner runtime gain claimed without enough evidence | Reports appropriately state only one tiny paired run and that 79 ms does not establish runtime benefit; counter reduction is supported. | `combiner_counters.csv`; member report; combiner screenshot | ALREADY RESOLVED in wording | Low | Keep claim limited to records/shuffle bytes. |
| I13 | Phase 2 P8, topology, weak scaling, overlap claims overstate evidence | Reports explicitly mark P8 skipped, single-host WSL2, weak nested induced-prefix graphs and near-equal blocking/nonblocking totals. | Phase 2 report, raw/summary CSV, weak datasets manifest | ALREADY RESOLVED in reporting | Medium | Maintain these caveats; no scaling rerun required for current claim. |
| I14 | Member 2 Phase 3 correctness report is stale | It says production mapper/reducer/driver/combiner absent; current merged sources exist. It can be an accurate dated handoff snapshot, but without an explicit date/status warning readers may interpret it as current. | `report/phase3_member2_correctness_report.md`; `src/hadoop/`; commit history | CONFIRMED | Medium | In final integrated report, label it as historical handoff and cite later implementation/results. Do not edit it during this task. |
| I15 | Official brief and final deliverables missing | No official course PDF, integrated final 6–8 page report, PPTX or video exists in repository inventory. External existence cannot be determined. | `rg --files` results; report files; guides | MISSING EVIDENCE | Critical | Obtain official brief and submit integrated report/presentation/demo as required. |

## 3. Technical findings

### Native parser and preprocessing

The prior concern is real at code level. `Graph::LoadFromEdgeList` skips blank lines/comments intentionally, then uses stream extraction for two `int`s. If extraction fails it silently skips; if either parsed ID is negative it silently skips. It does not verify end-of-record after the two integers, so `1 2 extra` is accepted as edge `1→2`. Integer overflow in C++ stream extraction sets failure and is silently skipped. Duplicate edge rows and self-loops are retained in `edges` and then inserted into CSR unchanged (`graph.cpp:56,79-98`).

`preprocessing/preprocess.py` requires exactly two whitespace-separated fields and counts wrong arity/non-integer values as invalid. It does not reject negative integers: `int()` accepts them and the code writes them as valid (`:32-40`). Thus the Phase 3 README statement “accepts records with two integer fields” is literally true but does not establish valid nonnegative vertex IDs. In current data, the historical `data/README.md` table reports zero invalid records and the Phase 3 validation test explicitly rejects non-digits and negatives, but no completed fresh run or persisted complete output was located in this investigation. Classification: confirmed robustness weakness, current cleaned dataset impact not established.

OpenMP and MPI drivers load through the shared Sequential `Graph`; they do not have separate edge-list parsing. Hadoop consumes prepared node TSV via `records.h`, which rejects invalid numeric values, negative IDs and noncanonical leading-zero IDs. Comparisons are consistent for valid nonnegative edge records and a common N convention. Current full graph data has max endpoint 4,847,570 and uses N=max+1. An edge list cannot represent trailing isolates above max endpoint; project docs explicitly recognize this.

### PageRank semantics

Sequential and OpenMP use `d=.85` defaults, uniform initial ranks, incoming CSR, duplicate multiplicity, self-loops and global dangling redistribution. OpenMP reductions handle dangling mass and L1 error; each thread writes a distinct destination rank from an immutable previous vector. MPI uses the same incoming graph and global Allreduce for dangling mass/error; `MPI_Irecv`/`MPI_Isend` requests complete through `MPI_Waitall`, with local contribution work between posting and wait. Hadoop driver sums dangling rank over the whole previous state and supplies identical D to all reducers. Reducer computes the same dangling-adjusted base and incoming contribution. Phase 3 comparison is one update; convergence runs in `streaming.py` are iterative and use global L1 threshold 1e-8. Phase 2 settings are documented separately (tolerance 1e-6/max 100). No confirmed semantic mismatch was found for valid inputs with the same N.

## 4. Test execution results

Environment: Linux/WSL workspace, g++ and Open MPI installed; Open MPI 4.1.6; no Hadoop/HDFS CLI and no phase3 task binaries. No MPI environment override variables were printed by the targeted environment probe. Tests were not rerun in this investigation; statuses below reflect the latest actual prior audit executions unless marked as diagnostic syntax check.

| Exact command | Executed? | Exit/status | Compilation | Did test cases run? | Finding |
|---|---|---|---|---|---|
| `bash tests/run_tests.sh` | Yes, prior comprehensive audit | Exit 0; PASS | Native suite compiled | Yes | Output: `All PageRank tests passed.` |
| `bash tests/phase2/mpi_pagerank/run_tests.sh` | Yes, prior comprehensive audit | Failed overall | Both MPI binaries compiled | No MPI algorithm test completed | Launcher fails `opal_ifinit: socket() failed with errno=1`; PMIx listener cannot start. CLI contract checks also fail due absent process output. Environment blocker, not algorithm result. |
| `python3 tests/phase3/streaming/test_pipeline.py` | Yes, prior comprehensive audit | Nonzero; 2 errors | No task compilation | No | Both tests fail before task logic with missing `build/phase3/mapper`. |
| `g++ -std=c++17 -Wall -Wextra -pedantic -fsyntax-only src/hadoop/{mapper.cpp,combiner.cpp,reducer.cpp,prepare.cpp}` (executed as four loop iterations) | Yes, this investigation | PASS | Syntax/type compilation succeeded | No runtime test | Does not produce binaries or prove linkage/functional correctness. |
| `bash tests/phase3/data_validation/run_tests.sh` | Earlier Phase 3 review | Incomplete/interrupted | N/A | First malformed-record test passed; manifest scan began | No suite completion/exit status; not a pass. |
| `python3 tests/phase3/streaming/test_hadoop.py` | No | Not executed | N/A | No | Missing built tasks/JDK jars and Hadoop CLI; setup downloads dependencies and was not run. |
| `python3 -m unittest discover -s tests/phase3/mapreduce_testing` | No | Not executed in recent audits | N/A | No | Historical member report has reference test claims; current command not executed here. |

MPI source tests are meaningfully designed: compare with Sequential across hand-built/random graphs and edge cases, assert iterations and vector properties, and check CLI values. Since MPI never initialized, they offer no current audit pass. Pipeline test uses the actual built C++ task executables, not a Python imitation; its missing-binary failure is strictly prerequisite/build order. Hadoop integration test separately invokes LocalJobRunner with two reducers and multiple iterations, so it is stronger than standalone sorting simulation but was not rerun.

## 5. Phase-by-phase requirement verification

### Phase 1

- Preprocessing enforces two fields and numeric conversion, counts malformed records; it does not reject negative IDs.
- Historical docs state 68,993,773 clean edges, 1,011,604,076 bytes and zero invalid records. Manifest repeats count/size/SHA. Fresh validation is incomplete, so treat as recorded historical evidence.
- Native graph parser is permissive and can silently discard malformed lines. Current dataset impact is unproven, not established as a cause of historical results.
- Directed semantics, duplicate edges, self-loops, dangling redistribution and OpenMP race avoidance are supported by code/test inspection.
- No scheduling comparison. Cache-sensitive locality/false-sharing/synchronization microbenchmarks exist, but cache counters are absent.

### Phase 2

- Ownership ranges and ghost metadata are implemented; source uses point-to-point, collectives, nonblocking exchange and wait completion.
- Test runner compile succeeded; process launch failed before test cases.
- Historical strong/weak P1/P2/P4 results use three measured runs; P8 skipped by RAM guard. Topology is one WSL2 host. Weak datasets are nested induced prefixes, with filtered boundary edges and changing vertex counts/process.
- Ping-pong has 1,000 samples per size. Overlap repeated 500 samples per mode; measured total medians are close. Current report does not claim a consistent nonblocking speedup.
- No issue requiring algorithm repair established here; fresh MPI integration remains environment blocked.

### Phase 3

- Mapper/reducer/combiner/preparation C++ source exists and passed syntax-only check. The documented build helper would create expected binaries; tests assume build already ran.
- Driver performs global dangling mass calculation, output graph fingerprint/coverage validation and L1 convergence checks.
- Historical local output and numerical comparison are internally consistent; all three sizes are LocalJobRunner one-iteration comparisons, with timing boundaries explicitly distinct.
- HDFS UI/fsck/replication evidence demonstrates data upload and recorded factor change. It does not establish successful full graph YARN PageRank.
- Failure reports honestly describe four failed/incomplete full graph attempts and tiny post-recovery success only. No full graph recovery correctness evidence.

## 6. Evidence and documentation gaps

The official course description PDF is absent. Team implementation guides explicitly say the official document remains authoritative and cannot substitute for it. `report/phase3_member2_correctness_report.md` describes an earlier point when production Hadoop tasks were absent; mark it as historical in the final package so it is not mistaken for current status. The Phase 2 report, Phase 3 member reports, memory report and previous audits are separate documents; no single integrated 6–8 page report was found. No presentation deck or recording was found in the repository; external materials are unknown. README/runbooks document setup, but local setup script downloads dependencies and was not invoked.

Historical validation distinctions:

- Dataset counts/hash: recorded in manifest/docs; no fresh full-file verification in this investigation.
- MPI: compilation and failure to launch are fresh from the preceding audit; all successful scaling numbers are historical evidence.
- Hadoop: task sources passed a fresh syntax-only compiler diagnostic here; no executable run; LocalJobRunner and YARN evidence are historical artifacts.
- Screenshot claims: prior audit opened the seven Phase 3 screenshots; they support narrow visible claims and do not prove full-graph distributed recovery.

## 7. Prioritized action plan

### Critical — before claiming final assignment compliance

1. Obtain the official SW401 project-description PDF and map its exact wording/deliverables.
2. Produce the integrated 6–8 page project report, final presentation and required live/recorded demo; include clear scope labels for LocalJobRunner, failed full-graph attempts and single-host MPI.
3. Do not claim successful distributed full-graph Hadoop execution or full-graph recovery unless a completed job, output comparison, counters and recovery evidence are actually available.

### High — close important technical/evidence gaps

1. Establish clean data validity with the existing Phase 3 validator completing successfully; specifically confirm nonnegative IDs and malformed count, then preserve command/output. The current historical table says zero malformed records, but does not state a separate negative check result.
2. Run the MPI correctness suite on a host where Open MPI/PMIx can initialize sockets; record compile, launch and each process-count outcome separately.
3. Run `scripts/phase3/build_streaming.sh` followed by pipeline tests in the documented local environment; run `test_hadoop.py` only with already provisioned pinned Hadoop dependencies.
4. Label the Member 2 Phase 3 report as a historical pre-integration handoff in final narrative.

### Medium — reproducibility and interpretation

1. Explain native loader permissiveness versus preprocessing/validator rules; avoid implying the parser itself rejects malformed data.
2. Keep max-ID-plus-one convention, trailing-isolate limitation, d/tolerance/iteration scope, and timing boundaries explicit.
3. Keep P8 scaling, cache counters, combiner timing and failure recovery limitations visible.

### Optional

Open each generated plot individually and verify axis units/labels against raw data before final export; existing traceability and report-linked plots are present, but this investigation did not view every generated chart.

## 8. Final readiness assessment

The previous native parser issue is a confirmed robustness weakness, not a confirmed corruption of the current cleaned dataset. Its impact on recorded results remains unproven. MPI test failure is an environment launch blocker after compilation, not an algorithm failure. Phase 3 mapper test errors are explained by unbuilt binaries; C++ syntax is valid, but runtime tests were not completed in this environment. Historical evidence supports local Hadoop correctness and HDFS replication observations, while full-graph distributed success and recovery remain unverified or explicitly failed. Missing authoritative assignment and final submission deliverables prevent a defensible “ready” verdict.

Only `docs/FINAL_ISSUES_VERIFICATION.md` was newly created in this investigation. No source, data, test, experiment, screenshot, report, or configuration file was changed.

## Current-state follow-up — 2026-12-23

The findings above describe the 2026-12-22 investigation, not the later verification. The previously blocked MPI launch and missing Phase 3 binaries were resolved in a project-local verification setup: MPI P=1–4 passes are in `evidence/bonus/hadoop_streaming/final_mpi_regression.log`; the Phase 3 build is logged in `final_streaming_build_20261222.log`, and the pipeline/reference suites pass in `final_pipeline_regression.log` (2) and `final_reference_tests.log` (7). TCP loopback tests pass 3/3, original PageRank Hadoop LocalJobRunner tests pass 2/2, and top-k Hadoop LocalJobRunner tests pass 4/4; logs are `final_tcp_regression.log`, `final_hadoop_pagerank_regression.log`, and `final_hadoop_topk_regression.log` in `evidence/bonus/hadoop_streaming/`. Focused preprocessing (5 tests) and the complete `tests/run_tests.sh` wrapper pass; see `evidence/verification/final_preprocessing_tests.log` and `final_full_tests.log`.

Both bonuses are implemented and locally verified. Hadoop success is LocalJobRunner-only, using project-local verified Hadoop 3.4.2 artifacts and Java 17.0.9; no successful distributed full-graph run or recovery is demonstrated. The official PDF is now in the repository but was not reliably previewable, so course-brief compliance remains unverified. The integrated report and PDF now exist; the final presentation/demo remains unlocated. Historical issue findings and failed attempts above are retained as a record of that earlier audit, not as the current test verdict.

The earlier parser warning is superseded by the current source: native graph loading and preprocessing reject negative/noncanonical IDs and extra fields with file/line diagnostics. The accepted-record counter now increments after successful write; the focused regression passed 5 tests. The full dataset validator was not rerun, so the historical manifest was not revalidated in this follow-up.
