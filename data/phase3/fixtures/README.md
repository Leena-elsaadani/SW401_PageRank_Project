# Phase 3 tiny graph fixture

`tiny_graph_nodes.tsv` uses the agreed node-state schema:

```text
vertex_id<TAB>current_rank<TAB>out_degree<TAB>neighbor_1,neighbor_2,...
```

It contains vertices 0 through 6, each initialized uniformly to `1/7` (serialized
as `0.14285714285714285`). Neighbor lists contain outgoing destinations. There
are 9 directed edge records total; duplicate records and self-loops are retained
and included in out-degree.

Edges by source:

- 0 → 1, 2
- 1 → 2
- 2 → 0, 3
- 3 → 2
- 4 → 4, 5, 5
- 5 → none
- 6 → none

This exercises ordinary directed edges, multiple incoming edges to vertex 2,
vertex 5 as a dangling vertex, vertex 6 as an isolated vertex, a self-loop at
vertex 4, and the duplicate edge 4 → 5. The two zero-out-degree rows have an
empty fourth field, represented by a final tab. This fixture records graph
structure and initial ranks; the corresponding one-step reference is in
`expected_one_iteration.tsv`.

## One-iteration reference

`expected_one_iteration.tsv` has two tab-separated columns:

```text
vertex_id<TAB>expected_rank
```

It contains exactly one row for each vertex ID from 0 through 6. Values are
serialized with up to 17 significant decimal digits (`%.17g`-equivalent), enough
to round-trip IEEE-754 double precision.

The reference performs exactly one update from uniform rank `1/7`, with damping
factor `d = 0.85` and `N = 7`. As in the Sequential implementation, each target
gets:

```text
(1 - d) / N + d * (incoming contribution sum + dangling_rank / N)
```

An incoming contribution is the source's current rank divided by its outgoing
edge-record count. Edge direction is source to listed destination. Duplicate
edge records and self-loops are included independently in both the incoming
sum and the source out-degree.

Vertices 5 and 6 have no outgoing edges, so their combined initial dangling
rank is `D = 2/7`. Its globally and uniformly redistributed amount per vertex
is `d * D / N = 0.85 * (2/7) / 7 = 0.0346938775510204` (approximately). The
calculation follows the update in `src/sequential/pagerank.cpp`, but computes
one update directly; it does not apply convergence-based early stopping.
