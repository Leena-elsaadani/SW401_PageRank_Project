# Phase 1 — Sequential and OpenMP PageRank

**SW401 – Parallel and Distributed Data Processing**  
**Dataset:** SNAP LiveJournal directed graph  
**Team:** Leena, Maya, Dareen, and Youssef  
**Submission date:** To be confirmed

## Abstract

Phase 1 establishes a sequential PageRank reference, preprocesses the LiveJournal edge list, and evaluates shared-memory OpenMP parallelism. The C++ implementation stores incoming edges in CSR, retains original direction and duplicate records, redistributes dangling mass uniformly, and stops on global L1 change. Historical repeated experiments cover 100 MiB and 500 MiB cleaned-file prefixes with 1, 2, 4 and 8 OpenMP threads. A new four-thread sweep compares static, dynamic and guided schedules at four chunk sizes. A persistent C++17 thread pool was added and checked against Sequential; its converged 100 MiB run improves on Sequential at 2, 4 and 8 workers, with decreasing efficiency. A gprof run provides sampled CPU profiles because `perf` was unavailable; no hardware cache-miss counters are claimed.

## Contents

1. Objective and dataset · 2. Preprocessing · 3. PageRank and implementation · 4. Experimental design · 5. Results · 6. Memory and limitations · References

## 1. Objective and dataset

PageRank repeatedly distributes each vertex's current score along its outgoing edges. Each iteration scans graph structure, updates millions of destination scores and aggregates dangling-node rank. The project uses the SNAP `soc-LiveJournal1` directed social-network graph. The cleaned full file has 4,847,571 logical IDs (maximum observed endpoint plus one), 68,993,773 directed edge records and 1,011,604,076 bytes. The smaller inputs are ordered prefixes, not random samples.

| Input | Bytes | Logical vertices | Directed edge records | Construction |
|---|---:|---:|---:|---|
| 100 MiB prefix | 104,857,589 | 4,847,571 | 8,015,157 | Cleaned-file prefix |
| 500 MiB prefix | 524,287,992 | 4,847,571 | 37,672,977 | Cleaned-file prefix |
| Full cleaned graph | 1,011,604,076 | 4,847,571 | 68,993,773 | Complete cleaned file |

Counts and hashes are recorded in `data/phase3/manifests/dataset_manifest.csv`; these are historical manifest facts, not a full validation rerun during this update. An edge-list representation cannot prove how many trailing isolated IDs above the maximum endpoint exist.

## 2. Preprocessing

`preprocessing/preprocess.py` reads two nonnegative decimal vertex IDs per accepted edge record. It skips blank lines and full-line comments, reports malformed lines with path and line number, and writes a cleaned edge list. Direction, duplicate edges and self-loops are retained. Prefix samples are created from the cleaned ordering. The accepted-record counter is incremented only after parsing and writing, so it matches the output line count. The focused preprocessing suite passed five tests, including the count regression; `bash tests/run_tests.sh` also passed. Logs are in `evidence/verification/task_gaps_20261223/phase1_preprocessing.log`.

## 3. PageRank and implementation

With damping `d`, vertex count `N`, dangling mass `D_t`, and directed source-neighbor relation `u → v`, the update is:

$$
PR_{t+1}(v) = \frac{1-d}{N} + \frac{dD_t}{N} + d\sum_{u\to v}\frac{PR_t(u)}{outdegree(u)}
$$

All solvers initialize rank uniformly. A source with zero out-degree contributes no edge term; its mass is summed globally and redistributed uniformly. Duplicate edges contribute separately. Native convergence uses the global L1 difference and a maximum iteration cap; the experiments below use `d=0.85`, tolerance `1e-6`, maximum 100 iterations. Phase 1 validation checks rank sums and per-vertex agreement with the sequential reference.

`src/sequential/graph.cpp` creates incoming-edge CSR: destination `v` owns a row of incoming source IDs. A source out-degree array supports contribution division. The sequential solver computes dangling mass, updates destinations, accumulates L1 error and swaps rank buffers. OpenMP applies runtime static/dynamic/guided schedules and parallel reductions for dangling mass and error; each destination writes a unique output slot, avoiding edge-level write races. The new `std::thread` pool keeps worker threads alive across iterations and divides destination ranges into disjoint work; worker partials are combined after each phase.

## 4. Experimental design

The historical Phase 1 experiment ran on Ubuntu 24.04 under WSL2 with g++ 13.3.0, OpenMP, four physical/eight logical cores and about 3.19 GiB reported available memory. It used one warm-up, five repetitions on 100 MiB and three on 500 MiB; medians, ranges and coefficients of variation are in `report/performance_evaluation.md` and `results/performance/`. Timer values measure solver iterations, not compilation or graph loading. These historical experiments should not be mixed with the later WSL strong-scaling run.

A separate three-run strong-scaling sample and the new thread-pool run both use the 100 MiB prefix, d=.85 and 29 converged iterations. The OpenMP schedule experiment uses four threads, static/dynamic/guided, chunks 1/8/64/256, and at least three runs for each cell. The thread pool uses 1/2/4/8 worker counts. `results/openmp_scheduling/combined_100mb_three_runs/` and `results/threadpool/20261222T231316Z/` retain raw and summary CSVs.

## 5. Results

### Historical OpenMP runtimes

| Dataset | Solver | 1 worker s | 2 workers s | 4 workers s | 8 workers s |
|---|---|---:|---:|---:|---:|
| 100 MiB | Sequential/OpenMP | 2.885/3.150 | 3.445 | 2.840 | 3.107 |
| 500 MiB | Sequential/OpenMP | 16.499/18.589 | 18.833 | 14.392 | 12.022 |

At 100 MiB, four-thread speedup against Sequential was 1.016×; at 500 MiB, four-thread speedup was 1.146× and eight-thread speedup 1.372×. OpenMP's one-thread overhead and the smaller input erase or reverse gains at lower worker counts. The larger input amortizes some parallel overhead, but efficiency still falls with worker count. Historical Karp–Flatt estimates were 1.388 (100 MiB) and 1.283 (500 MiB), both outside [0,1], so Amdahl and Gustafson numerical illustrations are unavailable for those calibrations; this is not repaired by substituting a guessed serial fraction.

| Dataset | Workers | Sequential speedup | OpenMP self-speedup | Efficiency |
|---|---:|---:|---:|---:|
| 100 MiB | 1 | 0.916 | 1.000 | 91.6% |
| 100 MiB | 2 | 0.838 | 0.914 | 41.9% |
| 100 MiB | 4 | 1.016 | 1.109 | 25.4% |
| 100 MiB | 8 | 0.929 | 1.014 | 11.6% |
| 500 MiB | 1 | 0.888 | 1.000 | 88.8% |
| 500 MiB | 2 | 0.876 | 0.987 | 43.8% |
| 500 MiB | 4 | 1.146 | 1.292 | 28.7% |
| 500 MiB | 8 | 1.372 | 1.546 | 17.2% |

![Historical 100 MiB OpenMP runtime plot.](../../plots/performance/20261116T202720Z/livejournal_100MB_runtime.png)

**Figure 1.** Historical repeated 100 MiB solver runtimes; error ranges and raw repetitions are in the run folder.

### OpenMP scheduling and C++17 thread pool

Median solver seconds for the four-thread scheduling sweep:

| Schedule | chunk 1 | chunk 8 | chunk 64 | chunk 256 |
|---|---:|---:|---:|---:|
| Static | 2.344 | 1.528 | 1.404 | 1.713 |
| Dynamic | 12.853 | 2.633 | 1.297 | 0.997 |
| Guided | 1.432 | 1.405* | 1.482 | 1.525 |

Dynamic chunk 256 was fastest in this sample; dynamic chunk 1 was slow because frequent scheduling increased overhead. Guided chunk 8 has five runs, while other cells have three. This is a workload-specific result and does not prove it is best at all graph sizes or thread counts.

The thread pool's converged 100 MiB medians at 1/2/4/8 workers were 3.110/2.312/1.685/1.478 s. Against this experiment's 2.550 s Sequential median, speedups are 0.820/1.103/1.514/1.725 and efficiencies are 82.0/55.1/37.8/21.6%. The effective Karp–Flatt fraction from P=2 is 0.813, within [0,1]. Amdahl estimates at P=4/P=8 are 1.163×/1.195×, compared with measured 1.514×/1.725×; Gustafson illustrations are 1.560×/2.307×. These theory values are projections from fixed-size data, not measurements or scaled-workload validation.

![Historical 500 MiB OpenMP runtime plot.](../../plots/performance/20261116T203814Z/livejournal_500MB_runtime.png)

**Figure 2.** Historical repeated 500 MiB solver runtimes. The source CSV remains the numeric reference.

## 6. Memory and limitations

Historical CSR microbenchmarks found shuffled traversal 4.48×, 3.44× and 5.50× slower than ordered traversal at 100 MiB, 500 MiB and full inputs. False-sharing and synchronization tests are isolated microbenchmarks, not direct PageRank speedups. `/usr/bin/time` recorded historical time and RSS; its cache-counter fields were blank. In the new profile, `perf` was absent, so gprof sampled CPU time: `ComputePageRank` accounted for 49.78% of sampled time and graph loading 16.74%. gprof does not measure cache misses. The new profile is `results/memory/gprof/20261223/`.

![CSR traversal locality experiment.](../../plots/memory/csr_locality.png)

**Figure 3.** Ordered and shuffled CSR traversal timings. These are locality microbenchmarks; no hardware cache miss counter is shown.

The tests and performance samples establish numerical agreement and workload-specific scaling, not a full-graph current benchmark for every implementation. Results vary with machine load, thread scheduling and graph size. No hardware cache miss count is available. The course brief itself was not visually previewed in this environment, so formal official-brief compliance remains unverified.

## References

1. SNAP, [LiveJournal social network dataset](https://snap.stanford.edu/data/soc-LiveJournal1.html).
2. `report/performance_evaluation.md`, historical Phase 1 methodology and repeated values.
3. Raw and summarized run data cited above; the evidence index lists additional paths.
