# Phase 3 Review Evidence

Review date: 2026-12-22; repository `/home/leena-wsl/SW401_Project`; HEAD `8f17d16`.

## Commands executed

| Command | Result | Evidence |
|---|---|---|
| `pwd && git status --short --branch && git log --oneline --decorate -12 && rg --files ...` | PASS | `/home/leena-wsl/SW401_Project`; `## main...origin/main`; HEAD `8f17d16`; initial status clean |
| `find docs/phase3 ...; git log --format=...` | PASS | Existing docs include `hadoop_environment.md`, `consistency_replication.md`; author and merge history inspected |
| Source inspection with `nl -ba` for mapper/reducer/combiner/prepare/driver/tests/docs | PASS | References in main review; key locations: mapper 7-14, reducer 6-16, combiner 5-9, prepare 12-27, streaming 21-44 and 107-137 |
| `find data ... -printf '%p %s bytes\n'; find results/phase3 ...` | PASS | Actual data: 100MB sample 104857589 bytes, 500MB sample 524287992, clean 1011604076; phase3 results and failure evidence present |
| `command -v hadoop; command -v hdfs; command -v java; command -v g++` | PASS (environment probe) | No output for Hadoop/HDFS; `/usr/bin/java` and `/usr/bin/g++` found |
| `python3 tests/phase3/data_validation/run_tests.sh` | FAIL (invocation) | Python parsed shell line 2 (`set -euo pipefail`) and raised SyntaxError; reran with bash |
| `bash tests/phase3/data_validation/run_tests.sh` | BLOCKED/INCOMPLETE | Printed PASS for malformed-record test; manifest scan had no further output across two 30-second waits, then process interrupted. No suite completion or exit status. |
| `python3 tests/phase3/streaming/test_pipeline.py; python3 -m unittest discover -s tests/phase3/mapreduce_testing -v; python3 tests/phase3/streaming/test_hadoop.py` | NOT EXECUTED | These followed the long-running command in a shell `&&` chain and were not reached after interruption. |

No source, configuration, test, dataset, Git, or branch files were changed. The two requested report files were absent before creation. No setup/download/build command was run.

## Recorded benchmark evidence

Source: `results/phase3/runtime/comparison.csv` (one iteration). Hadoop entries state LocalJobRunner, 2 reducers, combiner off:

| Dataset | Vertices (manifest) | Serial s | OpenMP s | MPI s | Hadoop local s | Hadoop rank sum |
|---|---:|---:|---:|---:|---:|---:|
| livejournal_100MB | 4,847,571 | 0.108 | 0.089 | 0.028623 | 47.450664 | 0.99999999989743033 |
| livejournal_500MB | 4,847,571 | 0.303 | 0.201 | 0.060676 | 160.377754 | 0.99999999993555238 |
| livejournal_clean | 4,847,571 | 0.662 | 0.423 | 0.139459 | 276.619026 | 1.0000000000006474 |

Source: `results/phase3/runtime/hadoop_validation.csv`: reported max absolute errors are `2.3716922523120409e-20`, `1.2536087619363645e-18`, `1.089623183347932e-17` respectively. These numbers are repository evidence and were not rerun in this review.

Source: `results/phase3/combiner/combiner_counters.csv` (tiny fixture, local, 2 reducers, one run per mode): off has map/reduce records 16/16 and shuffle 469 bytes; on has 16 map, 16 combine input, 13 combine output, 13 reduce input and 389 shuffle bytes. Times 2.381951s and 2.302517s are single observations.

## Failure and HDFS evidence

`docs/phase3/consistency_replication.md` reports an 8-block replication exercise from average factor 2 to 3. `results/phase3/failure/FAILURE_REPORT.md` identifies four incomplete/failed full-graph attempts, a final failed job with 9 failed and 9 killed maps plus 2 killed reducers, a degraded snapshot of one live DataNode/32 under-replicated/7 missing blocks, and a healthy post-recovery state. The same report says no full-graph correctness comparison or successful full-graph job exists; the post-recovery test was only seven vertices. `rereplication.csv` has only a header. These are committed records, not live cluster checks.

## Constraints and limitations

The host has Java and g++, but no Hadoop/HDFS CLI was found. Local build artifacts are absent from the enumerated tracked files and setup would download dependencies. Dataset validation scans three large files and did not finish within the observed 60-second window; it was interrupted without silently treating it as a pass. No Hadoop correctness number is newly calculated in this environment. No performance data was generated.

## Follow-up verification — 2026-12-23

The command outcomes above are from the earlier 2026-12-22 review. Later project-local verification resolved the missing runtime/build prerequisite for local tests. `evidence/bonus/hadoop_streaming/final_hadoop_pagerank_regression.log` records 2/2 original PageRank Hadoop integration tests passed under LocalJobRunner; `final_hadoop_topk_regression.log` records 4/4 top-k tests passed under LocalJobRunner. `final_streaming_build_20261222.log`, `final_pipeline_regression.log` (2 tests), and `final_reference_tests.log` (7 tests) record Phase 3 build/pipeline/reference status. This does not reverse the finding that distributed full-graph Hadoop execution and full-graph failure recovery are unverified. Full current status is in `report/FINAL_EVIDENCE_INDEX.md`.
