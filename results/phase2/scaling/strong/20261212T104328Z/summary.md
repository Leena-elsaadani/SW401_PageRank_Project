# Phase 2 strong scaling summary (20261212T104328Z)

Median solver time over successful measured runs; generated from raw_runs.csv by analyze_scaling.py. Single host: process scaling, not multi-node scaling.

| Implementation | p | Median s | Min–max s | S(p) self | E(p) self | S vs seq | Karp–Flatt | Comm. fraction | Runs ok | Verified |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Sequential | 1 | 2.741 | 2.482–3.926 | – | – | 1.00 | – | – | 3/3 | reference |
| MPI (processes) | 1 | 1.349 | 1.326–1.564 | 1.00 | 1.00 | 2.03 | – | 0.00 | 3/3 | pass |
| MPI (processes) | 2 | 1.085 | 1.059–1.325 | 1.24 | 0.62 | 2.53 | 0.609 | 0.67 | 3/3 | pass |
| MPI (processes) | 4 | 0.8605 | 0.8501–0.945 | 1.57 | 0.39 | 3.19 | 0.517 | 0.64 | 3/3 | pass |
| MPI (processes) | 8 | – | ––– | – | – | – | – | – | 0/3 | not_run |
| OpenMP (threads) | 1 | 3.109 | 2.613–3.692 | 1.00 | 1.00 | 0.88 | – | – | 3/3 | pass |
| OpenMP (threads) | 2 | 2.327 | 2.082–2.507 | 1.34 | 0.67 | 1.18 | 0.497 | – | 3/3 | pass |
| OpenMP (threads) | 4 | 1.45 | 1.374–1.633 | 2.14 | 0.54 | 1.89 | 0.289 | – | 3/3 | pass |
| OpenMP (threads) | 8 | 1.33 | 1.111–1.439 | 2.34 | 0.29 | 2.06 | 0.346 | – | 3/3 | pass |

Excluded from speedup/efficiency (incomplete or unverified):
- mpi p=8: verification=not_run, failed=['memory_skipped'], ok 0/3
