# Phase 3 MapReduce correctness testing

This directory currently contains an independent numerical check of the tiny
graph's one-iteration reference. It reads the agreed node-state fixture,
calculates the update using the sequential PageRank formula, and compares each
vertex with `data/phase3/fixtures/expected_one_iteration.tsv`.

Run on Windows from the repository root with:

```powershell
python -m unittest discover -s tests/phase3/mapreduce_testing -p "test_*.py" -v
```

The current checkout has no mapper, reducer, Combiner, job driver, or local
Streaming-style launcher. Consequently these tests do **not** claim to test
production mapper/reducer behavior. Local pipeline, mapper, reducer, and
Combiner validation are blocked until Member 4 supplies the implementation
paths and interface described in
`report/phase3_member2_interface_checklist.md`.
