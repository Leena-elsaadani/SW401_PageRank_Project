# Final Integrated Report — Gaps and Verification Status

This status register is aligned with `FINAL_INTEGRATED_REPORT.md`, `FINAL_EVIDENCE_INDEX.md`, and `FINAL_EVIDENCE_INVENTORY.md`. It distinguishes verified local behavior from historical measurements and unexecuted deployment scenarios.

## Completed and verified

- The preprocessing edge counter now increments only after a record is parsed and written. The focused command `python3 -m unittest tests.test_preprocessing` passed 5 tests; `bash tests/run_tests.sh` passed. Logs: `evidence/verification/final_preprocessing_tests.log` and `evidence/verification/final_full_tests.log`. The regression checks ignored comments/blanks, duplicates, self-loops, output records, and the printed accepted count. The fix did not rewrite historical data or benchmark results.
- Sequential/OpenMP regression tests passed. MPI PageRank tests and CLI checks passed at P=1, 2, 3, and 4; partitioning tests passed. Phase 3 build and two local pipeline tests passed. Current logs are linked from the evidence index.
- The TCP/RPC-style PageRank query service is implemented. Three loopback end-to-end tests passed on the tiny fixture. It is single-threaded and loopback-only; no remote or concurrent service benchmark was performed.
- The second MapReduce analysis is implemented as top-k PageRank. Hadoop 3.4.2 LocalJobRunner executed the job; 4/4 tests passed. The expected top-three fixture output matched, with 7 mapper outputs, 7 reducer inputs, and 3 reducer outputs. These are fixture/local results, not cluster results.
- The original Hadoop PageRank Streaming integration ran under Hadoop 3.4.2 LocalJobRunner and passed 2/2 tests. Java 17 and nine project-pinned Hadoop artifacts were verified by SHA-256; see `evidence/bonus/hadoop_streaming/environment_verified.txt`. The Hadoop command-line installation is absent.
- The report embeds 14 selected plots/terminal/screenshots from all three phases, including three user-supplied bonus screenshots. Its inventory catalogs 88 image paths. Complete logs and experiment artifacts remain in their historical locations.

## Partially verified or historical

1. Dataset manifest counts, byte sizes and digests are historical. The full dataset validation suite was not rerun during the latest verification.
2. Phase 1 repeated timing and memory/locality experiments, Phase 2 scaling/communication measurements, Phase 3 timing/correctness comparison, HDFS replication and YARN observations are historical records. Their environments, inputs, run counts and measurement boundaries are stated in the report.
3. Historical MPI strong and weak scaling used a single WSL2 host. MPI P=8 was skipped by a memory guard. Every rank loads the full graph before partitioning. Weak-scaling graphs are nested vertex-prefix induced subgraphs, not independent shards. P=4 edge imbalance and communication limit the interpretation.
4. The 100/500 MiB and full Phase 3 Hadoop comparison is a one-update, one-observation historical comparison. Hadoop wall time includes LocalJobRunner/job startup and shuffle while native figures use solver timers. It is not a fair speedup table and does not show a Hadoop crossover.
5. Hardware cache counters were unavailable. Locality and synchronization claims rely on recorded timings and microbenchmarks, not cache-miss measurements.
6. Hadoop-versus-Sequential per-vertex error data exist for the historical comparison. Direct equivalent per-vertex comparisons against OpenMP and MPI were not located.
7. Project-local LocalJobRunner success is verified for both jobs, but there is no Hadoop CLI or distributed cluster execution in the current environment. No full-graph distributed Hadoop success is claimed.

## Unverified, unavailable, or not demonstrated

- **Official course-brief compliance: UNVERIFIED.** The official PDF file is present, and a text transcription was supplied in the conversation, but the original five pages could not be reliably rendered/visually inspected in this environment. No formal compliance claim is made from the inaccessible visual source.
- Four historical full-graph distributed Hadoop attempts failed or remained incomplete. HDFS degraded/recovered snapshots and a seven-vertex post-recovery run exist, but there is no successful full-graph job or full-graph recovery correctness result.
- No multi-node MPI run, MPI P=8 result, successful full-graph distributed Hadoop run, or measured distributed Hadoop crossover is available.
- The final presentation deck/recording was not found in the accessible repository; whether it exists elsewhere is unknown. Team full names/order, student identifiers if required, and submission date also need confirmation.
- The final PDF was generated together with 15 page previews from the Matplotlib figure canvases; every preview for the latest PDF run was visually inspected. The title was shortened after the first final preview showed it clipped. This checks renderer layout, including visible figures, equations, tables, captions, section order and page numbers. No installed PDF rasterizer/reader (`pdftoppm`, `pdftocairo`, Ghostscript, MuPDF, or PDF Python reader) was available to independently render the encoded PDF pages, so inspection of the encoded PDF itself is not claimed.
- The supplied `phase2_final_report_DFG_Video.pdf` is present and identified by the system as a 10-page PDF. It could not be extracted or visually inspected because PDF reader/rasterizer utilities are unavailable. Phase 2 material in the integrated report is therefore drawn from repository Markdown, plots and experiment records, with the existing data-flow diagram; no content is attributed to the unreadable PDF.

## Remaining work for stronger evidence

- Run `bash tests/phase3/data_validation/run_tests.sh` on an adequately provisioned host and retain fresh output.
- Obtain balanced, multi-node MPI measurements including P=8 where resources allow.
- Run and validate full-graph Hadoop on an actual cluster, including failed-worker task retries, HDFS before/after state, and full-graph correctness after recovery.
- Collect direct per-vertex comparisons against all native implementations and repeated, boundary-matched cross-model measurements.
- Confirm the presentation/demo and cover-page administrative details.
- Independently rasterize the encoded PDF with a PDF utility when one is available; the current 15 renderer previews were inspected page by page.

## PDF status

The final PDF was regenerated from the current integrated Markdown by `report/render_integrated_report_pdf.py`. It has 15 pages and is 940,631 bytes (2026-12-23 00:29:38 +0200). All 15 renderer-produced page previews for this version were visually inspected; the encoded PDF could not be independently rasterized because no PDF reader/rasterizer is installed. The exact latest command and metadata are recorded in `report/FINAL_EVIDENCE_INDEX.md`; existing render logs v1–v5 are retained as historical outputs.
