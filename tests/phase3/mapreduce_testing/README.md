# Phase 3 MapReduce correctness testing

This directory currently contains an independent numerical check of the tiny
graph's one-iteration reference. It reads the agreed node-state fixture,
calculates the update using the sequential PageRank formula, and compares each
vertex with `data/phase3/fixtures/expected_one_iteration.tsv`.

Run on Windows from the repository root with:

```powershell
python -m unittest discover -s tests/phase3/mapreduce_testing -p "test_*.py" -v
```

These tests are an independent reference-model suite; they do **not** test
production mapper/reducer behavior. The former handoff statement that
production components were absent reflects the checkout inspected by Member 2
and is retained in that historical report. The
production Streaming implementation and local launcher were added later.
Current production pipeline tests are in `tests/phase3/streaming/`, and the
PageRank and top-k LocalJobRunner results are logged under
`evidence/bonus/hadoop_streaming/`. The latest 7/7 reference result is
`evidence/bonus/hadoop_streaming/final_reference_tests.log`; current scope and
limitations are summarized in `report/FINAL_EVIDENCE_INDEX.md`.
