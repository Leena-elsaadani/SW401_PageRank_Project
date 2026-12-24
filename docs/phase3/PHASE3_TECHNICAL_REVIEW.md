# Phase 3 Independent Technical Review

Review date: 2026-12-22. Scope is the committed repository at `8f17d16` on `main`. This review is read-only except for this report and its companion evidence file.

## Executive summary

**NOT READY – MAJOR ISSUES REMAIN.** The Streaming design addresses the usual global dangling-mass error: `streaming.py` scans the complete prior state and supplies the same global mass to every reducer. The mapper and combiner retain graph structure, and committed local results report single-iteration comparison against Serial on all three dataset sizes with very small maximum errors. However, the present environment has no `hadoop`/`hdfs` commands or prepared build artifacts, so those claims could not be reproduced here. More importantly, no full-graph HDFS/YARN job completed: four attempted full graph jobs failed or became unavailable under a single-host constrained cluster, and no full-graph fault recovery correctness was demonstrated. The measured Hadoop runs use LocalJobRunner, so they do not establish distributed scaling or cluster fault tolerance. Dataset checks did not finish in this review because full-file validation was still running after 60 seconds and was interrupted.

## Repository and Git state

Branch `main`, HEAD `8f17d16`, tracking `origin/main`; initial working tree clean. Recent Phase 3 history includes Member 1 dataset validation (`256b37c`), Member 2 correctness checks (`972661e`), Member 4 Streaming implementation and tests (`65a9bd8` onward, authored by Youssef Islam Kamel), and Member 3 HDFS replication/failure documentation (`2503cba`, Dareen Emam). Member 1 and 2 identities follow commit author/email; merged PR commits are also present. This attributes changes from history, not filenames.

## Architecture overview

`prepare.cpp` converts cleaned directed edge pairs into one node row for every ID in `[0,N)`, with initial uniform rank, out-degree, and ordered adjacency. Hadoop Streaming mapper emits destination contributions and a structure record for each source. A structure-preserving combiner aggregates contributions by key. Reducer uses a driver-supplied graph size and dangling mass to compute the next rank. `streaming.py` orchestrates separate jobs, scans output, checks rank sum and adjacency fingerprints, computes global L1 change, and optionally checks the first iteration against a reference. Native Serial/OpenMP/MPI programs and comparison scripts provide reference measurements.

## Dataset and graph semantics audit

The manifest records 100 MiB-prefix, 500 MiB-prefix, and full cleaned edge files, with logical `N=4,847,571=maxID+1`; files are actually present (104,857,589; 524,287,992; and 1,011,604,076 bytes). The full ID range is supported by the data contract and the `prepare` converter’s explicit N, preserving IDs with no incident edges inside the range. It cannot represent trailing isolated vertices above the maximum endpoint; the project convention therefore defines those out of scope. Prefixes are explicitly prefixes of the cleaned list, not independent random samples.

Fixture validation declares directed edges, duplicate preservation, self-loop preservation, dangling vertices and explicit isolates. `prepare.cpp` pushes every input edge, so duplicates and loops remain and out-degree is adjacency length. Mapper parses the prepared node contract via `parse_node`; malformed records fail via `run`/`require` in shared headers. The dataset validation test checks SHA, counts, prefix identity and fixture semantics. It did not complete during this review, so manifest/checksum accuracy is **not independently verified here**. Other native loaders and their ID/duplicate policies require examination against the Phase 3 contract before claiming identical semantics; committed small and large comparison artifacts are stronger evidence of output parity only for the tested inputs.

## Mapper audit

At `src/hadoop/mapper.cpp:7-14`, each input row is parsed, every outgoing edge emits `target, C, rank/outdegree`, and every node emits one `S` state record, including empty adjacency. The shared parser receives the row and emits each listed destination; thus duplicate edges/self-loops contribute separately. Reducer’s tagged-value contract is compatible. Numeric and structural validation is delegated to `records.h`; no malformed-input negative integration evidence was executed here. Mapper does not itself emit dangling mass; the driver computes it from all prior ranks.

## Reducer audit

`src/hadoop/reducer.cpp:6-16` reads N and dangling mass from arguments, groups each key, requires a state record, drops only prior rank while preserving degree/adjacency, then computes `(1-d+d*D)/N + d*incoming` for `d=.85`. This is mathematically appropriate when D is the global dangling-rank sum. `streaming.py:21-44,107-120` calculates that sum over the complete state and passes it to every job invocation. Thus this implementation does not rely on a reducer-local subtotal. Output is the next node-state TSV. One reducer and multi-reducer test coverage is documented; this environment could not execute the Hadoop integration suite. The group parser and records parser are critical shared code and should remain covered by malformed and missing/duplicate-state tests.

## Hadoop workflow audit

`streaming.py:47-73,75-137` creates one job per iteration, chooses LocalJobRunner or `hadoop jar`, passes reducer count and the global mass, retrieves output for validation, checks unchanged graph structure/rank sum, calculates L1 change, and stops below `1e-8` or at the iteration cap. Subprocess failures propagate (`check=True`), while output/evidence directories must be fresh. Default is one iteration; full iterative PageRank is available when requested. Driver-side full-state download and scan each iteration limits scalability and makes local memory/disk proportional to graph size. Comparison results specifically measure one iteration. In this environment Hadoop could not run because `hadoop` and `hdfs` are absent and `build/phase3` dependencies/binaries are not prepared.

## HDFS audit

`cluster/` and `docs/phase3/consistency_replication.md` describe a NameNode, ResourceManager and three worker containers on one host. Replication experiment evidence records 8 blocks moving from replication 2 to 3; configured/observed values are documented, but this review did not independently query a live cluster. This is a multi-container single-host experiment, not independent physical worker failure evidence. Upload/output paths and streaming invocation are documented in `scripts/phase3/README.md`; the script uploads input once and creates per-iteration HDFS directories. Cleanup is not automatic, preserving outputs but accumulating data. There is no successful full-graph distributed execution evidence.

## Cross-implementation correctness

The Hadoop reducer uses damping .85, uniform initialization from prepared state, directed outgoing adjacency and global dangling redistribution. Convergence is global L1 `<1e-8` in the driver; max iterations are user selected. The fixture includes duplicates, a self-loop and isolates. Committed `results/phase3/runtime/hadoop_validation.csv` reports 4,847,571 vertices and maximum absolute error of 2.37e-20 (100MB), 1.25e-18 (500MB), 1.09e-17 (full) for one iteration; rank sums are close to one. These are recorded evidence, not rerun results. Tiny fixture output is also paired with reducer tests in source. No fresh Hadoop-to-reference comparison was possible, so correctness is supported by source and committed evidence but not independently reproduced.

## Testing results

The only attempted execution was `bash tests/phase3/data_validation/run_tests.sh`. It began successfully and printed PASS for malformed-record rejection, then entered the manifest content scan; it produced no further output within two 30-second waits and was interrupted. Record it as **BLOCKED/INCOMPLETE**, not pass. The Streaming pipeline and Hadoop suites were in the same chained command and were never reached. No build was attempted because Hadoop/JAR dependencies are absent and setup scripts download dependencies (disallowed by review constraints). Test outcomes and commands are in the evidence companion.

## Combiner and counters

`combiner.cpp:5-9` preserves S state and sums C values, an associative addition for contribution values; it tolerates contribution-only local groups. It is enabled explicitly by the runner. Committed tiny fixture counters report 16 map records, 16 combine input/13 output, 16 reduce input without combine vs 13 with combine, and shuffle 469 vs 389 bytes. These show record/shuffle reduction in that LocalJobRunner fixture; timings 2.382s vs 2.303s are one run each and do not establish a performance improvement. The code captures a subset of counters; HDFS bytes and comprehensive task timing are not in its explicit counter list. No combiner performance claim should exceed the fixture evidence.

## Fault tolerance

Hadoop provides retry/commit mechanisms as platform behavior, and partial counters include failed/killed tasks. The project’s four full-graph attempts did not complete. The Member 3 report records a degraded snapshot of 1 live DataNode, 32 under-replicated and 7 missing blocks, then recovery to healthy state; a tiny fixture succeeded after recovery. The evidence does not establish successful full-graph retry recovery, output correctness after worker loss, or a complete re-replication time series. Therefore actual fault-tolerance demonstration is incomplete despite platform capabilities and partial failure observations.

## Performance results audit

`results/phase3/runtime/comparison.csv` gives one-iteration times for Serial/OpenMP/MPI and Hadoop on each of the three datasets. Hadoop is explicitly “local, 2 reducers, combiner off”; it is not a distributed Hadoop comparison. Reported Hadoop times are 47.451s, 160.378s, 276.619s; native values are solver timings. `hadoop_validation.csv` supports numerical agreement. `combiner_counters.csv` is a tiny fixture with one run per mode. Local results do not support cluster speedup claims; differing timing scope (Hadoop job submission/JVM vs native solver) is documented and still makes raw speedup comparisons non-equivalent. Other results directories include native repeated runs and Phase 2 experiments, not evidence of completed full-graph Hadoop jobs. Dataset sizes and worker count are stated; hardware is a constrained single host in failure docs. Hadoop cluster performance and meaningful repeated distributed runs are missing.

## Assignment compliance matrix

| Requirement | Sources/evidence | Verification | Status | Remaining action |
|---|---|---|---|---|
| Hadoop mapper/reducer PageRank | `src/hadoop/*.cpp`, local correctness CSV | Source + recorded local result | PARTIALLY COMPLETE | Re-run fixture and retain output/logs |
| Global dangling mass | `scripts/phase3/streaming.py:21-44,107-120` | Source inspection | COMPLETE | Retain test evidence |
| Multiple dataset sizes | manifest, runtime CSV | Committed results; data test incomplete now | PARTIALLY COMPLETE | Reproduce hashes/counts and Hadoop comparison |
| Correctness comparison | expected fixture, runtime validation CSV | Recorded values, not rerun | PARTIALLY COMPLETE | Re-run comparison in clean environment |
| HDFS configuration/replication | cluster config, replication CSV/docs | Recorded 8-block experiment | PARTIALLY COMPLETE | Capture reproducible config and live evidence |
| Combiner | `combiner.cpp`, tiny counters | Source + one fixture run evidence | PARTIALLY COMPLETE | Repeat paired experiment and report variance |
| Counters | streaming driver and counter CSVs | Recorded subset | PARTIALLY COMPLETE | Capture relevant complete counters |
| Fault tolerance/retries | failure report/logs | Four failed attempts; tiny post-recovery pass | PARTIALLY COMPLETE | Successful controlled recovery + correctness run |
| Distributed Hadoop execution | HDFS/YARN reports | Full graph failures only | NOT VERIFIED | Complete a successful cluster run |
| Performance comparison | runtime CSV | One iteration, LocalJobRunner | PARTIALLY COMPLETE | Repeated comparable cluster/native runs with scope stated |
| Final demonstration/documentation | runbook/member reports | Files exist; no end-to-end demo verified | NOT VERIFIED | Demonstrate from clean setup |

## Integration issues and severity

| Severity | Finding | Evidence and consequence |
|---|---|---|
| HIGH | No successful full-graph HDFS/YARN PageRank run | `results/phase3/failure/FAILURE_REPORT.md`; distributed correctness/performance remains unproven |
| HIGH | Failure recovery was not demonstrated to successful full-graph output | Same report; partial counters and recovered tiny graph do not satisfy full graph recovery |
| MEDIUM | Performance comparison mixes local Hadoop job wall time with native solver timing and has no distributed Hadoop result | `results/phase3/runtime/comparison.csv`; avoid speedup conclusions |
| MEDIUM | Validation suite did not finish during independent review | Full-file scan was still running after 60s; no completion result |
| MEDIUM | Driver downloads/scans full output each iteration | `scripts/phase3/streaming.py:113-120`; scalability and storage burden |
| LOW | Hadoop runner only captures selected counters and combiner timings have one observation per mode | `streaming.py:16-18,70-72`; evidence cannot establish robust performance differences |

## Missing evidence and recommended next steps

1. On a provisioned environment, execute the documented setup/build/test commands; retain complete stdout, stderr, exit codes and tool versions.
2. Complete a successful multi-reducer HDFS/YARN full-graph iteration (or label reduced graph scope explicitly), verify all ranks against Serial, and preserve counters and node configuration.
3. Run a controlled worker/task failure experiment with retries, successful completion, output comparison and a complete replication timeline.
4. Re-run dataset validation to completion and independently verify manifest hashes and prefix identity.
5. Collect repeated paired Hadoop combiner runs and full relevant counters; report median/dispersion and avoid comparing LocalJobRunner to native timings as distributed speedup.
6. Record exact hardware, Hadoop/YARN settings, reducer count, block size, replication, iteration policy and timing boundaries in final results.

## Final readiness assessment

**NOT READY – MAJOR ISSUES REMAIN.** The core local Streaming workflow is carefully structured and the repository contains meaningful recorded correctness evidence. Final submission claims about successful distributed Hadoop execution, full-graph fault recovery, and Hadoop performance at cluster scale are not supported. Complete the successful cluster run and recovery evidence, rerun tests from a clean documented setup, and revise comparisons to state their measurement scope before submission.

## Follow-up verification — 2026-12-23

This review documents the 2026-12-22 environment. Since then, project-local Java 17.0.9 and SHA-verified Hadoop Streaming 3.4.2 artifacts were used to execute the original PageRank integration suite (2/2) and top-k suite (4/4) with Hadoop LocalJobRunner. Phase 3 build, pipeline (2 tests), and reference (7 tests) also passed; logs are listed in `report/FINAL_EVIDENCE_INDEX.md`. The earlier statements that no local Hadoop execution could be reproduced are historical. The main limitation remains: no successful distributed full-graph Hadoop execution or full-graph recovery was established. No Hadoop cluster result should be inferred from LocalJobRunner.
