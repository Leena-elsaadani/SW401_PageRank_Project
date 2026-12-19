# Phase 2 weak scaling summary (20261212T105428Z)

Median solver time over successful measured runs; generated from raw_runs.csv by analyze_scaling.py. Single host: process scaling, not multi-node scaling.

| p | Input | Edges | Edges/process | Median s | Min–max s | E_w(p) | Comm. fraction | Runs ok | Verified |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | livejournal_weak_2000000epp_p1 | 2000019 | 2000019 | 0.1512 | 0.1467–0.1569 | 1.00 | 0.00 | 3/3 | pass |
| 2 | livejournal_weak_2000000epp_p2 | 4000032 | 2000016 | 0.1614 | 0.1516–0.1617 | 0.94 | 0.09 | 3/3 | pass |
| 4 | livejournal_weak_2000000epp_p4 | 8000054 | 2000014 | 0.3103 | 0.3058–0.3198 | 0.49 | 0.34 | 3/3 | pass |
| 8 | livejournal_weak_2000000epp_p8 |  | – | – | ––– | – | – | 0/3 | not_run |

Excluded from speedup/efficiency (incomplete or unverified):
- mpi p=8: verification=not_run, failed=['memory_skipped'], ok 0/3
