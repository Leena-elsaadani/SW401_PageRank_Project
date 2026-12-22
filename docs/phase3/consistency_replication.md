# Consistency and replication (Member 3)

Setup: Hadoop 3.4.2, one NameNode, one ResourceManager, and three worker
containers on a single GitHub Codespaces host. HDFS default replication was 2.

## Replication

The recorded replication experiment covered 8 blocks. Changing the requested
replication factor from 2 to 3 changed average block replication from 2.0 to
3.0, with 0 under-replicated blocks in both recorded states. See
[`results/phase3/hdfs/replication_experiment.csv`](../../results/phase3/hdfs/replication_experiment.csv).

## Failure experiment

The full-graph failure experiment did not complete successfully. Four
full-graph job logs are present, which exceeds the requested two-attempt
threshold; no additional full-graph run was started. The latest run failed
after `worker3` exited unexpectedly and the planned `worker1` termination
left HDFS blocks unavailable. At the degraded snapshot, HDFS reported 1 live
DataNode, 32 under-replicated blocks, 7 missing blocks, and 0 corrupt blocks.
No measured DataNode-death detection duration, complete re-replication series,
successful full-graph job, or full-graph correctness comparison is available.
See [`results/phase3/failure/FAILURE_REPORT.md`](../../results/phase3/failure/FAILURE_REPORT.md).

The three workers each run both a DataNode and a NodeManager, so terminating a
worker affects storage and computation separately. The latest job log recorded
9 failed map tasks, 9 killed map tasks, and 2 killed reduce tasks before
failing; these are partial counters from a failed job, not completed-run
metrics.

## Consistency

HDFS files are written once (with append) by a single writer. Data is guaranteed
visible to new readers after the file is closed (or after `hflush`); it does
not provide general concurrent-update semantics. A restarted DataNode reports
its blocks again, allowing the NameNode to restore replicas. MapReduce commits
the output of one successful attempt per task, so a retried task does not
duplicate records. Each PageRank iteration reads a finished, immutable output
directory.

## MapReduce limitations

Each PageRank iteration is a new job with startup cost and rewrites the graph
to HDFS. Contributions and graph structure pass through the shuffle. A
complete full-graph shuffle-byte count was not produced because none of the
full-graph jobs completed; partial counters must not be presented as a
successful iteration's metrics.

The post-recovery seven-vertex fixture passed with 2 reducers and matched its
expected output. It is a small-sample validation only, not a substitute for a
full-graph result. Its counters are in
[`results/phase3/failure/tiny_sample_post_recovery.csv`](../../results/phase3/failure/tiny_sample_post_recovery.csv).
