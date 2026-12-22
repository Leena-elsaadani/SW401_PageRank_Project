# Member 3 Phase 3 failure report

**Outcome:** fallback report. No successful full-graph PageRank result is
available. At the outset, four identifiable full-graph attempts were already
present in the workspace logs. Counting these conservatively exhausts the
two-attempt budget, so no additional full-graph attempt was started.

## Full-graph attempts

The run IDs below are the Unix timestamps used in the existing evidence
directories. Every listed job is a failed or incomplete full-graph run; none
is a `SUCCEEDED` run.

| # | Run ID / start (UTC) | Job / observed outcome | Exit evidence |
|---|---|---|---|
| 1 | `1797958120` / 2026-12-22 16:48:40 | `application_1797957380400_0002`; map subprocesses failed with code 141. The client later ended with `Unknown Job` at 17:08:24. | ResourceManager container exited 143 at 16:51:48. A final streaming/script exit code was not retained. |
| 2 | `1797959270` / 2026-12-22 17:07:50 | `application_1797959284795_0002`; a map task failed with `DiskErrorException`: requested 644,307,499 bytes while its NodeManager directory had at most 555,474,944 bytes available. | `worker3` exited 143 at 17:10:36 and ResourceManager exited 143 at 17:11:26. A final streaming/script exit code was not retained. |
| 3 | `1797961170` / 2026-12-22 17:39:30 | `application_1797960871513_0002`; the log reached map 100%, reduce 0%, then the client reported `Unknown Job` at 17:50:13. | ResourceManager exited 143 at 17:41:46. No successful completion or final wrapper exit code was retained. |
| 4 | `1797961808` / 2026-12-22 17:50:08 | `application_1797961798977_0002`; after block-read failures, the job ended `FAILED` at 17:57:51. The driver recorded `hadoop` returning exit status 1. Partial counters: 9 failed map tasks, 9 killed map tasks, 2 killed reduce tasks, 818,958 map input records, and 34,906,324 map output records. These are not full-dataset completion metrics. | `worker3` exited 143 at 17:52:20, before the recorded `worker1` kill at 17:53:18. The intentional `worker1` kill exited 137; the ApplicationMaster was on `worker2`. |

Container lifecycle events also show a `worker1` exit 137 at 17:33:40 with no
matching event in the retained failure timeline; its cause is not established
by the available evidence. Exit 143 is consistent with SIGTERM and is not, by
itself, proof of an OOM kill. The inspected container states did not report
`OOMKilled=true`.

## HDFS observations

| Observation | Live DataNodes | Under-replicated | Corrupt | Missing |
|---|---:|---:|---:|---:|
| Latest attempt baseline, fsck at 17:51:00 | 3 | 0 | 0 | 0 |
| Degraded report saved at 17:57:54 | 1 | 32 | 0 | 7 |
| Degraded diagnostic snapshot after `worker3` restarted | 2 | 0 | 0 | 0 |
| Post-recovery fsck at 18:05:03 | 3 | 0 | 0 | 0 |

The latest job log contains `BlockMissingException` errors for
`/sw401/phase3/failure-1797961808/input.tsv`. The failed run never produced a
post-failure fsck, a complete re-replication timeline, or a full-graph
correctness comparison. The cluster was restored with `docker compose up -d`;
the saved post-recovery fsck reports HEALTHY.

## Resource evidence and likely cause

The full node table was 665,958,629 bytes (about 635 MiB), generated from a
1,011,604,076-byte cleaned edge list. The Codespaces host has 2 CPUs, 7.8 GiB
RAM, no swap, and 3.3 GiB free on `/workspaces` at the degraded snapshot.
Most directly, a NodeManager local-output allocation requested 644,307,499
bytes when its directory could provide at most 555,474,944 bytes. The local
scratch error and container SIGTERM events point to resource pressure on this
single-host Codespaces cluster; the available evidence cannot establish OOM as
the cause of each termination.

Recommended next step: run the full graph on a higher-spec host with sufficient
NodeManager-local disk headroom, or use a reduced graph and label all results
as sample-only. Do not extrapolate the seven-vertex check to full-graph
performance or correctness.

## Deliverables and gaps

Available:

- Original evidence is preserved in
  `results/phase3/archive/member3-pre-recovery-20261222T1800Z/`.
- `failure_timeline.csv`, `fsck_before_failure.txt`,
  `dfsadmin_degraded.txt`, and the tiny fixture evidence.
- Degraded and recovered diagnostics in
  `diagnostics-degraded-20261222T1800Z/` and
  `diagnostics-recovered-20261222T1804Z/`.
- Four full-graph job logs and their driver logs are preserved under
  `full_graph_attempts/`; the relevant latest-log tail and container events
  are also in the degraded diagnostics directory.
- A fresh seven-vertex HDFS sample passed after cluster recovery. See
  `tiny_sample_post_recovery.csv` and `tiny_sample_post_recovery.log`.

Missing or incomplete:

- `rereplication.csv` contains only its header; no complete time series was
  recorded. The failure timeline ends at T2, so T3-T7 were not observed.
- No `fsck_after_failure.txt`, `fsck_after_restart.txt`,
  `dfsadmin_after_restart.txt`, `job_counters.txt`, `task_retries.log`,
  `daemon_events.log`, or full-graph correctness output was produced.
- `results/phase3/hdfs/fsck_after_failure.txt` is absent.
- `results/phase3/hdfs/screenshots/` and
  `results/phase3/failure/screenshots/` contain no images. Manual screenshots
  of the NameNode DataNodes view and YARN nodes/job view remain missing.
