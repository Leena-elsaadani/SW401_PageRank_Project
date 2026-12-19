# Member 2 interface checklist for Member 4

## Confirmed from the current repository

- The node-state input schema is
  `vertex_id<TAB>current_rank<TAB>out_degree<TAB>neighbor_1,neighbor_2,...`.
- Neighbor lists are outgoing destinations. Directed edge records, duplicates,
  self-loops, dangling vertices, and isolated vertices must be retained.
- The tiny graph has vertices 0 through 6 and 9 directed edge records.
- The one-step fixture has two columns: `vertex_id<TAB>expected_rank`.
- Sequential PageRank uses damping 0.85 by default, initializes ranks uniformly
  when it starts from scratch, and redistributes global dangling mass uniformly
  each iteration.
- Phase 2 MPI precedent calculates dangling mass globally with `MPI_Allreduce`;
  this is not a confirmed Phase 3 MapReduce design.
- No production mapper, reducer, Combiner, Phase 3 driver, or Streaming script
  is present in the current tracked or searched workspace.

## Needed from Member 4 before integration tests

1. Mapper source path.
2. Reducer source path.
3. Mapper input format and whether it accepts the agreed node-state rows
   directly.
4. Mapper intermediate output format, including key/value separators.
5. Reducer input format.
6. Reducer final output format and whether it matches the node-state schema or
   the two-column reference schema.
7. Sort/grouping key and exact sort command/options.
8. How graph structure is carried through the shuffle so vertices with no
   incoming contributions remain present.
9. How the globally summed dangling mass is supplied to every reducer. A
   reducer-local dangling subtotal is not equivalent to the global value.
10. How vertex count `N` is supplied.
11. How isolated vertices and zero-outdegree rows are represented end to end.
12. How iterations are orchestrated and how updated ranks become the next
    iteration's input.
13. Whether a Combiner exists, its source path, and how to enable/disable it.
14. The reproducible local command that runs the actual mapper and reducer.
15. Output precision and the agreed numerical comparison tolerance.

## Message to send Member 4

> I confirmed the node-state input schema and tiny-graph semantics, but this
> checkout has no Phase 3 mapper/reducer implementation or local launcher.
> Please provide the mapper and reducer source paths; mapper input, intermediate,
> reducer input, and final output formats; sort/group key; graph-structure and
> isolated-vertex preservation approach; global dangling-mass and `N` strategy;
> iteration strategy; local execution command; output precision and comparison
> tolerance; and whether a Combiner exists and how to toggle it. I need these
> before I can write truthful production integration tests.
