# Phase 3 dataset preparation and validation

## Available datasets

The manifest at `data/phase3/manifests/dataset_manifest.csv` records the
measured byte size, directed edge-record count, endpoint ID coverage, inferred
vertex count, maximum ID, SHA-256, sampling method, and validation status for
each Phase 3 edge-list input.

- `data/samples/livejournal_100MB.txt` is the first complete edge records from
  the cleaned file that fit within the preprocessing script's 100 MiB target.
- `data/samples/livejournal_500MB.txt` is built the same way using a 500 MiB
  target. Both files are prefixes, not random samples, and their sizes can be
  slightly below their targets because the script does not split an edge line.
- `data/processed/livejournal_clean.txt` contains all cleaned edge records and
  is the full dataset input. The raw source is not duplicated in Phase 3.

`preprocessing/preprocess.py` skips blank lines and full-line comments, accepts
exactly two canonical nonnegative ASCII decimal IDs per record, rejects extra
fields and malformed/out-of-range IDs with a file and line error, preserves
each directed pair including duplicates and self-loops, and creates samples by
reading the beginning of the cleaned file. Preprocessing writes to a temporary
file and replaces the cleaned output only after a complete successful scan. The
manifest values above were measured from the files currently present; they
were not copied from the historical expected-count table.

## Manifest fields

- `dataset_name`: stable identifier used by validation tests.
- `relative_path`: path from the repository root.
- `file_size_bytes`: exact measured bytes.
- `logical_vertex_count`: `max_vertex_id + 1`, matching the Sequential graph
  loader's implicit dense ID range for an edge list.
- `distinct_source_ids`, `distinct_target_ids`: unique IDs in each endpoint
  position, counted separately.
- `distinct_edge_vertex_ids`: unique IDs appearing in either endpoint
  position. This is not necessarily the logical vertex count.
- `max_vertex_id`: largest endpoint ID in the file.
- `edge_count`: valid directed edge records; duplicate records count
  separately.
- `sha256`: lowercase SHA-256 of the exact file bytes.
- `sampling_method`: full input or prefix construction and target.
- `validation_status`: `PASS` when format, manifest metrics, checksum, and
  applicable prefix checks pass.

The full file has 4,847,571 distinct endpoint IDs and maximum ID 4,847,570, so
its inferred logical count agrees with the documented SNAP vertex count. The
prefixes also reach ID 4,847,570, so the current Sequential loader infers the
same 4,847,571-sized ID range for each sample even though many IDs do not occur
in those sample edges. For PageRank on a prefix, absent IDs in that range are
effectively zero-degree vertices under this convention. IDs above the largest
observed endpoint cannot be inferred from an edge list; any trailing isolated
vertices would need a separate authoritative vertex list or explicit node
count. The edge-derived distinct-ID counts make this distinction visible.

## Validation procedure

From the repository root, run:

```bash
./tests/phase3/data_validation/run_tests.sh
```

The tests stream each dataset once to validate two nonnegative integer fields
per edge, count records and distinct endpoint IDs, and calculate byte size and
SHA-256. They also check that each sample is byte-for-byte a prefix of the
cleaned file, and check the tiny node-state fixture's vertex coverage,
out-degrees, duplicate edge, self-loop, and direction. The expected one-step
file is checked for one finite, nonnegative rank per fixture vertex and a rank
sum near one.

Large input files are not loaded into memory. Manifest metrics and checksums
are collected in one streaming scan per dataset, using compact ID bitmaps. The
prefix check separately streams the sample and the matching beginning of the
cleaned file. The SNAP data files are local inputs and must not be modified or
committed to Git.

## Prefix-sample limitation

The samples preserve the beginning and original order of the cleaned edge
list. They are not random samples and can overrepresent vertices or graph
regions that occur early in that ordering. Their PageRank results should not
be presented as representative random subgraphs. Keep this method visible in
runtime comparisons and manifests.
