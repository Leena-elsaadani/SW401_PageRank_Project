# Hadoop environment

Recorded 2026-12-22T18:05:03Z. Docker Compose cluster in GitHub Codespaces on ONE physical host:
1 NameNode, 1 ResourceManager (with JobHistory server), 3 workers (each a DataNode and a NodeManager).
This is a multi-container cluster, not a multi-machine one.

## Host
```
Linux codespaces-cc7885 6.8.0-1073-azure #82~22.04.1-Ubuntu SMP Tue Oct 27 22:13:07 UTC 2026 x86_64 x86_64 x86_64 GNU/Linux
CPUs: 2
               total        used        free      shared  buff/cache   available
Mem:           7.8Gi       5.6Gi       434Mi        67Mi       2.1Gi       2.2Gi
Swap:             0B          0B          0B
Filesystem      Size  Used Avail Use% Mounted on
/dev/loop4       32G   25G  4.9G  84% /workspaces
Docker version 29.9.2-2, build a82e528901260c8df6073311379eac65f92db204
```
## Containers
```
Hadoop 3.4.2
Source code repository https://github.com/apache/hadoop.git -r 84e8b89ee2ebe6923691205b9e171badde7a495c
Compiled by ahmarsu on 2025-08-20T10:30Z
Compiled on platform linux-x86_64
Compiled with protoc 3.23.4
From source with checksum fa94c67d4b4be021b9e9515c9b0f7b6
This command was run using /opt/hadoop/share/hadoop/common/hadoop-common-3.4.2.jar
openjdk version "11.0.33.1" 2026-11-17
OpenJDK Runtime Environment Temurin-11.0.33.1+1 (build 11.0.33.1+1)
OpenJDK 64-Bit Server VM Temurin-11.0.33.1+1 (build 11.0.33.1+1, mixed mode, sharing)
g++ (Ubuntu 13.3.0-6ubuntu2~24.04.2) 13.3.0
Python 3.12.3
/opt/hadoop/share/hadoop/tools/lib/hadoop-streaming-3.4.2.jar
hdfs://namenode:9000
Total Nodes:3
         Node-Id          Node-State  Node-Http-Address  Number-of-Running-Containers
   worker2:45055           RUNNING     worker2:8042                           0
   worker3:42125           RUNNING     worker3:8042                           0
   worker1:37313           RUNNING     worker1:8042                           0
```
## Configuration
See `cluster/conf/` and `cluster/docker-compose.yml`.
Heartbeat and NodeManager expiry timeouts are shortened to about 60 s for the failure experiment.

## Phase 3 full-graph run status

The generated full node table was 665,958,629 bytes (about 635 MiB); its cleaned
edge-list source was 1,011,604,076 bytes. Four full-graph attempts are evidenced
in the job logs, and none completed successfully. One MapReduce task reported
that it needed 644,307,499 bytes for local output while the applicable
NodeManager directory had at most 555,474,944 bytes available. This is direct
evidence of insufficient local scratch capacity for that task. The host has
only 2 CPUs and no swap; these constraints make CPU, memory, and disk
contention plausible contributors, but the captured evidence does not prove
that all container terminations were caused by OOM. See
[`results/phase3/failure/FAILURE_REPORT.md`](../../results/phase3/failure/FAILURE_REPORT.md)
for per-attempt outcomes and recovery diagnostics.

After recovery at 2026-12-22T18:04Z, all three DataNodes and all three YARN
NodeManagers were registered. HDFS fsck reported 0 under-replicated, corrupt,
or missing blocks. No successful full-graph result or metrics are claimed.

## Later local integration verification — 2026-12-23

This cluster record above describes the historical Codespaces multi-container
attempts and their failures. Separately, project-local Java 17.0.9 and
SHA-verified Hadoop Streaming 3.4.2 artifacts were later used for LocalJobRunner
integration tests. The original PageRank suite passed 2/2 and the top-k suite
passed 4/4; the top-k fixture output matched its expected result. Logs and
dependency verification are indexed in `report/FINAL_EVIDENCE_INDEX.md`.
LocalJobRunner is not HDFS/YARN cluster execution, and the later test results do
not establish a successful full-graph distributed run or recovery.
