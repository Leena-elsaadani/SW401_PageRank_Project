# Phase 1 two-minute video script

This is a recording script, not a completed video. Use the 100 MiB prefix so
preprocessing and runs stay short. Commands assume `sequential_pagerank` and
`openmp_pagerank` have been built at the repository root.

## Terminal sequence

```bash
python3 preprocessing/preprocess.py --help
python3 -m unittest tests.test_preprocessing -v
./sequential_pagerank --graph data/samples/livejournal_100MB.txt --damping 0.85 --tol 1e-6 --max-iter 100
./openmp_pagerank --graph data/samples/livejournal_100MB.txt --damping 0.85 --tol 1e-6 --max-iter 100 --threads 4 --schedule dynamic --chunk 256
cat results/openmp_scheduling/combined_100mb_three_runs/summary.csv
```

If the preprocessing CLI does not support `--help` in the checked-out version,
show `sed -n '1,100p' preprocessing/preprocess.py` instead. The commands run
PageRank and the focused unit tests; they do not recreate the historical sample
files or reproduce every benchmark table during recording.

## Timed narration

**0:00–0:20 — Dataset and objective**

“We use the directed SNAP LiveJournal graph. A vertex receives rank from its
incoming neighbors, while dangling rank is redistributed uniformly. The
100 MiB file is a prefix of the cleaned edge order, so it has the full
max-ID-based vertex range but only part of the edge set.”

**0:20–0:40 — Preprocessing and validation**

“The preprocessing script validates two integer IDs per edge record, preserves
duplicates and direction, and reports accepted output records. The focused
tests check malformed input, comments, blank lines and the accepted-record
count.”

**0:40–1:10 — Sequential and OpenMP**

“The sequential implementation builds incoming-edge CSR and computes one
destination at a time. OpenMP uses the same data and rank formula, with
reductions for dangling mass and convergence error. I’m showing four threads
with dynamic scheduling and chunk 256, the best median in our 100 MiB
four-thread schedule sweep.”

**1:10–1:40 — Results and bottlenecks**

“The sweep compared static, dynamic and guided schedules at four chunk sizes,
with at least three measurements per case and rank checks on every run. Dynamic
chunk 1 was slow because dispatch overhead was high; dynamic chunk 256 had the
fastest median in this experiment. The result depends on graph size, thread
count and machine load.”

**1:40–2:00 — Close**

“We also added a persistent C++17 thread pool. On the 100 MiB converged run it
was faster than the sequential baseline at two, four and eight workers, but
efficiency fell as workers increased. The measurements and raw repetitions are
saved in the repository; they are not claims about unmeasured full-graph
behavior.”

## Expected screen views

1. Dataset and preprocessing script.
2. Five passing preprocessing tests.
3. Sequential and four-thread OpenMP output.
4. Schedule median table and result folders.
