# Final Integrated Report — Gaps and Verification Status

This status register follows the integrated report and evidence index. It separates newly reproduced tests and measurements from historical project evidence, fixture-based validation, and unavailable deployment work.

## Completed and verified

- **Preprocessing:** the accepted-edge counter fix is in `preprocessing/preprocess.py`; the regression test checks accepted versus rejected input and output counts. Five focused tests passed and `bash tests/run_tests.sh` passed. Logs: `evidence/verification/final_preprocessing_tests.log` and `evidence/verification/final_full_tests.log`.
- **Sequential/OpenMP/thread pool:** regression tests pass. A C++17 persistent thread pool reuses the graph loader and is compared rank-by-rank against Sequential. The 100 MiB converged thread-pool benchmark has three runs at 1/2/4/8 workers. OpenMP static, dynamic and guided schedules were measured at several chunks; results show strong chunk dependence and are specific to the tested host/input.
- **Memory profile:** `perf` was unavailable; gprof was run on the 100 MiB Sequential workload. It identifies sampled CPU time, not cache misses. No hardware cache-miss count is claimed.
- **MPI:** root-only graph loading and edge-balanced contiguous destination ranges are implemented. Each rank receives only its local partition. Partitioning tests and MPI PageRank/CLI regression tests passed at P=1–4. New three-run 100 MiB strong and nested-induced-subgraph weak scaling completed at P=1/2/4/8 and verified output against Sequential. All runs were on one WSL2 host; root temporarily holds the full graph and partition payloads.
- **TCP query bonus:** implemented as a loopback, single-threaded service. Three loopback end-to-end tests passed; see `evidence/bonus/hadoop_streaming/final_tcp_regression.log` and user screenshot `evidence/bonus/screenshots/tcp_query_tests.png`.
- **Top-k MapReduce bonus:** implemented as a second Streaming analysis with deterministic vertex-ID tie breaking and duplicate handling. Four tests passed, including Hadoop 3.4.2 LocalJobRunner execution. Fixture counters were 7 mapper outputs, 7 reducer inputs and 3 reducer outputs; expected top-three output matched. See `evidence/bonus/hadoop_streaming/final_hadoop_topk_regression.log`, `topk_localjobrunner_verified.tsv`, and screenshots `evidence/bonus/screenshots/topk_integration_tests.png` and `topk_localjobrunner_output.png`.
- **Original Hadoop PageRank:** Hadoop 3.4.2 LocalJobRunner integration passed 2/2 tests with actual mapper/reducer execution. Local Java/JAR dependency versions and hashes are recorded in `evidence/bonus/hadoop_streaming/environment_verified.txt`. This is not distributed Hadoop evidence.
- **Reports:** Phase 1 and Phase 2 PDFs exist at 5 and 6 pages, respectively. The integrated report and this register retain the distinction between local tests, historical experiments and distributed work.

## Partial, historical, or limited evidence

1. Dataset manifest sizes, counts and digests are historical; the full dataset validator was not rerun in the latest verification.
2. Existing 100/500 MiB and full-graph native/Hadoop comparison values are historical one-update or phase-specific runs with different timer boundaries. Thread-pool measurements cover 100 MiB only. A fresh repeated, boundary-matched comparison of every model at all three sizes is unavailable.
3. OpenMP schedule results and thread-pool results are single-host measurements. The selected schedule/chunk depends on the tested workload; no universal best schedule is established.
4. MPI strong scaling is single-host process scaling, not a cluster experiment. Weak scaling uses nested induced subgraphs over vertex-ID prefixes, not independent shards. The new P=8 measurements supersede the earlier statement that P=8 was skipped, but only for the new 100 MiB experiment.
5. MPI edge balancing improves the measured edge-count spread, but root-side temporary memory, ghost exchange, reductions and host contention remain. The communication overlap estimate is derived from different timing scopes and is approximate; total timings show no consistent nonblocking advantage.
6. The gprof profile does not measure cache misses. Hardware counters were unavailable.
7. Phase 3 LocalJobRunner executes real Streaming mapper and reducer processes locally. It does not establish distributed Hadoop cluster execution. Historical HDFS/YARN observations remain historical, and the four full-graph attempts failed or were incomplete.
8. The TCP service is single-threaded and loopback-only. No remote deployment or concurrent-load benchmark is available.

## Unverified or unavailable

- **Official course-brief compliance: UNVERIFIED.** The official PDF could not be reliably previewed page-by-page. The text supplied in conversation is not used to claim visual inspection or certify all requirements.
- No successful full-graph distributed Hadoop run or full-graph recovery-correctness result is available. Current WSL does not have Docker integration, so no new worker-stop experiment could be run.
- No multi-node MPI result is available. The new P=8 data are single-host only.
- The project has not demonstrated a Hadoop performance crossover or a fresh all-model 100/500 MiB/full-graph comparison with matched timing boundaries.
- The final presentation/deck/video was not found in the accessible repository. Team full names/order and submission date need confirmation before submission.
- The supplied `phase2_final_report_DFG_Video.pdf` could not be reliably rendered or visually inspected in this environment. Its contents are not attributed as sources in the integrated report.

## Remaining work

- Run the full dataset validation suite on a host with adequate memory.
- Run MPI across multiple nodes and repeat the distributed tests where infrastructure permits.
- Run the full graph on a functioning Hadoop cluster, record HDFS blocks/replication/DataNodes, stop a worker during a long job, and verify retries and output correctness. If full graph cannot finish, run and label the 100 MiB case.
- Collect repeated, timer-boundary-matched cross-model measurements for all requested sizes and compare per-vertex outputs at a common iteration count.
- Confirm the presentation/demo and cover-page administrative details with the team.

## PDF status

The integrated PDF was regenerated from the latest Markdown using `MPLCONFIGDIR=/tmp/sw401-mpl python3 report/render_integrated_report_pdf.py --preview-dir /tmp/sw401-final-report-pages-final`. The renderer reported 16 pages and 14 figures; the PDF is 950,167 bytes, modified 2026-12-23 02:07:22 +0200. All 16 renderer-produced page previews were inspected. The PDF itself could not be independently rasterized by a separate reader utility in this environment.
