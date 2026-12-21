# Phase 3 — Member 4 Streaming experiments

## What was measured

Each implementation ran **one PageRank update** from uniform ranks with
damping 0.85 and global redistribution of dangling mass. The iteration cap
was one and the L1 tolerance was 1e-8. These are single observations on a
shared workstation. Other validation jobs overlapped some runs. The samples
are prefixes of the same cleaned edge list. All three inputs have 4,847,571
logical vertices. The [manifest](../data/phase3/manifests/dataset_manifest.csv)
records exact byte counts, SHA-256 values and sampling details.

The workstation used an Intel Core i7-12650H, GCC 15.3.1 with C++17 and -O3,
MPICH 5.0.3, Temurin 17.0.9 and Hadoop 3.4.2 LocalJobRunner. OpenMP used
four threads. MPI used four local processes. Hadoop used the local filesystem,
two reducers and no combiner for the size comparison.

| Input | Directed edges | Serial solver (s) | OpenMP solver (s) | MPI solver (s) | Local Hadoop job (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 100 MiB target | 8,015,157 | 0.108 | 0.089 | 0.0286 | 47.451 |
| 500 MiB target | 37,672,977 | 0.303 | 0.201 | 0.0607 | 160.378 |
| Full | 68,993,773 | 0.662 | 0.423 | 0.1395 | 276.619 |

[Raw timings](../results/phase3/runtime/comparison.csv) use each native
implementation's internal solver timer. Loading, MPI graph partitioning and
reference verification are excluded. Serial and OpenMP report whole
milliseconds. Hadoop timing includes JVM launch, scheduling, Streaming
processes, shuffle and writing output. Conversion, input inspection, upload
and result verification are excluded. The timing scopes differ, so these
values cannot establish a distributed speedup.

![Measured times for all three inputs and four implementations.](phase3/screenshots/runtime.png)

*Measured times for all three inputs and four implementations.*

## Correctness

The driver checks the rank sum within 1e-8, contiguous vertex IDs and a
64-bit fingerprint of each adjacency field, including the degree. The
[per-vertex comparison](../results/phase3/runtime/hadoop_validation.csv)
independently checks every resulting rank against the Phase 1 solver with
a 1e-12 absolute tolerance. The largest observed difference was 1.09e-17 on the full graph. OpenMP and MPI also passed the per-vertex check.
The fixture tests additionally checked three successive updates with both
combiner settings and convergence on an all-dangling graph.

![Pipeline tests and maximum rank errors against the sequential reference.](phase3/screenshots/validation.png)

*Pipeline tests and maximum rank errors against the sequential reference.*

![Five completed local jobs and seven output vertices](phase3/screenshots/jobs.png)

*Five completed local Hadoop jobs and the seven fixture vertices with the combiner enabled.*

## Combiner experiment

The fixed seven-vertex fixture includes duplicate edges, a self-loop, a
dangling destination and an isolate. Both jobs used two reducers and the
same initial dangling mass of 2/7. Both matched the fixture reference.

| Combiner | Mapper output | Combine in | Combine out | Reducer input | Shuffle bytes | Spilled records | Job (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Off | 16 | 0 | 0 | 16 | 469 | 32 | 2.382 |
| On | 16 | 16 | 13 | 13 | 389 | 26 | 2.303 |

The [paired counters](../results/phase3/combiner/combiner_counters.csv)
show 80 fewer shuffle bytes (17.1%). Combining happens after mapping, so
the mapper emits the same 16 records in both runs. The 79 ms timing
difference from one tiny pair is insufficient to establish a runtime benefit.
Local shuffle bytes do not measure traffic between machines. Hadoop omitted
failed-task counters from the [job summaries](../results/phase3/job_summaries.txt), so those fields are NA.

![Local Hadoop counters with the combiner disabled and enabled.](phase3/screenshots/combiner.png)

*Local Hadoop counters with the combiner disabled and enabled.*

## Limits and cluster handoff

A seven-vertex update already took around two seconds as a complete job.
Repeated updates incur that job launch overhead and materialize the entire
graph between steps. Even the smallest prefix emitted 12,862,728 mapper
records, including the structure of every logical vertex. The
[large-job counters](../results/phase3/runtime/hadoop_counters.csv)
show how that intermediate data grows with edge count. Global checks on the
driver also require a full state scan and, on HDFS, a download per step.

The [runbook](../scripts/phase3/README.md) includes the HDFS commands for
the team cluster. Distributed execution, HDFS block placement, replication
and worker recovery remain unverified by these local runs.
