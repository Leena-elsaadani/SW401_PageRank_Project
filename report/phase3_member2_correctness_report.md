# Phase 3 Member 2 correctness report

## Status summary

- Independent tiny-graph reference verification: **COMPLETE**
- Reference-model graph edge cases: **COMPLETE**
- Production mapper tests: **BLOCKED** — mapper source and contract are absent.
- Production reducer tests and global dangling-mass validation: **BLOCKED** —
  reducer source and global aggregation strategy are absent.
- Local Streaming-style integration: **BLOCKED** — no mapper, reducer, driver,
  launcher, or intermediate record contract is present.
- Sequential C++ executable/API comparison: **BLOCKED** — this Windows
  environment has no detected C++ compiler, and the WSL Docker Desktop
  distribution has no `/bin/bash`.
- Combiner comparison: **NOT APPLICABLE in this checkout** — no Combiner
  implementation was found; validate if Member 4 supplies one.
- Technical handover/interface checklist: **COMPLETE**

## Scope and inspected repository files

Work was limited to independent reference validation, test reporting, and
handover. No production implementation was changed.

Inspected:

- `README.md`
- `data/phase3/README.md`
- `data/phase3/fixtures/README.md`
- `data/phase3/fixtures/tiny_graph_nodes.tsv`
- `data/phase3/fixtures/expected_one_iteration.tsv`
- `data/phase3/manifests/dataset_manifest.csv`
- `tests/phase3/data_validation/run_tests.sh`
- `tests/phase3/data_validation/test_data_validation.py`
- `src/sequential/graph.h`, `graph.cpp`, `pagerank.h`, `pagerank.cpp`, `main.cpp`
- `src/openmp/pagerank_omp.h`, `pagerank_omp.cpp`, `main.cpp`
- `src/mpi/pagerank/README.md`, `mpi_pagerank.h`, `mpi_pagerank.cpp`, `main.cpp`
- `src/mpi/partitioning/partition.h`, `partitioner.h`, `partitioner.cpp`
- `tests/run_tests.sh`, `tests/test_pagerank.cpp`, `tests/data/tiny_graph.txt`

The full workspace search, including hidden/ignored files where practical,
found no Phase 3 mapper, reducer, Combiner, Hadoop job driver, or local
Streaming launcher. Phase 2 MPI code is present and uses `MPI_Allreduce` for
global dangling mass; that is prior art, not a Phase 3 MapReduce contract.

## Files created and modified

Created:

- `tests/phase3/mapreduce_testing/test_reference_correctness.py`
- `tests/phase3/mapreduce_testing/README.md`
- `report/phase3_member2_interface_checklist.md`
- `report/phase3_member2_correctness_report.md`
- `results/phase3/correctness/local_correctness.csv`

Modified:

- None. Existing fixtures, validation, Phase 1/2 code, and any production
  Hadoop files were not edited.

## Formula and reference verification

The sequential implementation initializes ranks uniformly when starting a
calculation. At each iteration it sums ranks for vertices whose out-degree is
zero into global dangling mass `D`, then computes:

```text
PR_new(v) = (1 - d) / N + d * D / N
            + d * sum(PR(u) / out_degree(u) for each edge u -> v)
```

The edge sum retains duplicate edge records independently. Self-loops
contribute to their own destination and count in source out-degree. The
OpenMP implementation follows the same update and globally reduces dangling
mass across threads.

For the checked-in fixture, `N = 7`, ranks start at serialized `1/7`, and
`d = 0.85`. Vertices 5 and 6 have out-degree zero, giving
`D = 0.2857142857142857` (the floating-point representation of `2/7`) and
dangling share `0.0346938775510204` per vertex. The independently calculated
one-step ranks are:

```text
0  0.11683673469387755
1  0.11683673469387755
2  0.35969387755102034
3  0.11683673469387755
4  0.096598639455782301
5  0.13707482993197279
6  0.056122448979591844
```

Compared with Member 1's `expected_one_iteration.tsv`, all seven vertex IDs
are present exactly once and the maximum absolute difference is
`5.551115123125783e-17`, below this reference-fixture check's `1e-14`
tolerance. The calculated rank sum is `0.9999999999999999`. The fixture is
numerically consistent; no replacement reference file is warranted. The
`1e-14` check applies only to the independently verified fixture, not to an
as-yet-unagreed production pipeline tolerance.

## Test architecture and executed results

`test_reference_correctness.py` independently parses the fixture and applies
the sequential update formula. It does not imitate or claim to test a mapper
or reducer. It checks:

- Fixture vertex coverage, 9 directed records, edge direction, duplicate
  `4 -> 5`, self-loop `4 -> 4`, dangling vertex 5, and isolated vertex 6.
- Global dangling mass and its uniform share.
- Every one-step rank against the expected fixture.
- Finite, nonnegative ranks and rank conservation.
- Independent reference-model cases for an all-dangling graph, a single
  dangling vertex, and a single vertex with a self-loop.

Executed command:

```powershell
python -m unittest discover -s tests/phase3/mapreduce_testing -p "test_*.py" -v
```

Result: **7 tests passed, 0 failed**. The detailed measured values and statuses
are recorded in `results/phase3/correctness/local_correctness.csv`.

The graph edge-case tests above validate the independent reference
calculation only. Production input parsing, mapper contributions, reducer
aggregation, malformed production records, graph-structure preservation,
and production edge-case behavior remain **BLOCKED**, not passed.

## Pipeline, dangling mass, and Combiner

No actual local mapper-to-sort-to-reducer pipeline could be run. In
particular, the global dangling mass strategy and how every reducer receives
`N` are not discoverable from this checkout. A reducer-local dangling subtotal
must not be treated as global mass. A one-reducer local test, if later added,
would not establish correctness for a multi-reducer Hadoop run.

No Combiner implementation or enable/disable control was found. Combiner
correctness is **NOT APPLICABLE in this checkout** and remains pending if
Member 4 supplies a Combiner.

## Commands and environment

Executed:

- The native Windows Python `unittest` command above — **PASS**.
- Branch/worktree and repository-wide mapper/reducer/Combiner search —
  confirmed clean starting worktree on `main` and no implementation files.
- Tool availability checks — Python 3.12.10 is available; no `gcc`, `g++`,
  `clang++`, or `cl` command was found.
- WSL status — the default `docker-desktop` distribution has no `/bin/bash`.

Not executed:

- `tests/run_tests.sh` and any C++/MPI suite: blocked by the missing compiler
  and usable Linux shell.
- `tests/phase3/data_validation/run_tests.sh`: not run; it is Member 1's
  validation suite and is outside this work's change scope.
- Hadoop cluster jobs: not run, as required.

## Acceptance status and remaining dependencies

- Independent reference calculation and fixture consistency: **COMPLETE**
- Numerical per-vertex comparison, max error, and rank sum: **COMPLETE**
- Reference-model tests for required tiny-graph semantics and selected
  synthetic edge cases: **COMPLETE**
- Production mapper/reducer input/output correctness: **BLOCKED** on Member 4's
  implementation paths and record contracts.
- Local Streaming-style execution and deterministic repeat: **BLOCKED** on
  Member 4's mapper/reducer and local command.
- Production global dangling-mass verification: **BLOCKED** on Member 4's
  strategy for globally aggregating and distributing `D` and `N`.
- Multi-reducer correctness: **BLOCKED** on Member 4's design and, for cluster
  execution, Member 3's Hadoop environment.
- Combiner equivalence: **NOT APPLICABLE** until an implementation and toggle
  exist.
- Sequential C++ comparison: **BLOCKED** until a C++ toolchain is available.

The exact unresolved interface questions and a ready-to-send request to Member
4 are in `report/phase3_member2_interface_checklist.md`.
