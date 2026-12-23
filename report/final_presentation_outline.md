# Final presentation and demo outline

This outline is for the team to record or present. It is not a recording. Keep
the spoken presentation near 8–10 minutes, then use the remaining time for a
short live demo and questions.

## Suggested sequence

1. **Problem and dataset (1 min):** PageRank on the directed SNAP LiveJournal
   graph; explain the cleaned graph, 100 MiB/500 MiB prefixes, and that the
   samples preserve edge order.
2. **Method and correctness (1 min):** common PageRank update, damping 0.85,
   dangling mass, CSR representation and one-update fixture checks.
3. **Phase 1 (1.5 min):** Sequential, OpenMP and persistent C++17 thread pool;
   show the 1/2/4/8 worker tables, scheduling sweep and the observed loss of
   efficiency at higher worker counts.
4. **Phase 2 (1.5 min):** edge-balanced contiguous destination ownership,
   ghost metadata, `MPI_Isend`/`MPI_Irecv`, `MPI_Waitall` and `MPI_Allreduce`;
   show strong/weak scaling and the communication-region plot. State that MPI
   ran on one host, not across nodes.
5. **Phase 3 (1.5 min):** mapper, combiner, reducer and iterative driver; show
   LocalJobRunner results and counters. Separate local execution from the
   historical HDFS/YARN work and disclose failed/incomplete full-graph attempts.
6. **Bonus features (1 min):** loopback TCP `GET` query service (3/3 tests) and
   top-k PageRank Streaming job (4/4 tests; fixture output matched). Neither
   bonus has a distributed-cluster test claim.
7. **Comparison and lessons (1 min):** explain solver-time versus Hadoop job
   wall-time boundaries, sequential/OpenMP/MPI scaling, scheduling/communication
   overhead, and MapReduce job startup/shuffle/materialized-state costs.
8. **Limitations and close (0.5 min):** no demonstrated successful full-graph
   distributed Hadoop job or full-graph worker-failure recovery; official brief
   visual compliance and team-only course deliverables remain to be confirmed.

## Demo options

Choose one short route and rehearse it beforehand:

- **Native route:** run the tiny graph sequential/OpenMP checks, then one
  100 MiB MPI command with `--verify`; show the saved three-run scaling summary.
- **TCP route:** start the query service on loopback, send one `GET` request,
  and show the saved 3/3 test output.
- **Hadoop route:** run the seven-vertex top-k fixture using LocalJobRunner and
  show the expected top-three rows and counters. State that this is a local
  runner.

Do not attempt the full graph or Docker worker-failure experiment live. The
current WSL environment has no Docker CLI integration, and large graph jobs can
take longer than a live demo.

## Team-only preparation before recording

- Confirm full team member names, role assignments and submission date.
- Obtain any dataset approval that the instructor requires.
- Decide which member presents each phase and record the videos/demo.
- Check the official brief against the final report in a PDF viewer and resolve
  any course-specific formatting requirements.
