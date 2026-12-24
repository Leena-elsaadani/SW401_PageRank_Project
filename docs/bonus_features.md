# Optional Bonus Features

The Fall 2025 brief describes a Phase 2 client/server bonus exposing one system operation through TCP/RPC with a client timeout, and a Phase 3 second MapReduce job that extends the analysis. It does not specify a required operation or second-job metric. The implementation choices below are explicit project interpretations: query a computed PageRank by vertex ID, and rank the highest PageRank vertices.

## TCP PageRank query service

`src/query/server.cpp` loads the edge list once, computes PageRank once at startup with the existing sequential graph and algorithm, then serves newline-delimited `GET <vertex_id>` requests on loopback TCP. Replies are `OK <id> <rank>` or `ERR <reason>`. Invalid syntax, invalid IDs, out-of-range vertices, oversized/incomplete requests, and socket failures are handled without terminating the service. The request is bounded to 128 bytes and a client read to five seconds. `scripts/phase2/query_client.py` applies a client-side timeout (default 2 s); timeout means no response was received before the deadline and cannot distinguish a slow server from a crashed/unreachable one.

Build with `scripts/phase2/build_query_service.sh`. Run `build/query/pagerank_query_server --graph data/processed/livejournal_clean.txt --port 4100`, then query with `python3 scripts/phase2/query_client.py 127.0.0.1 4100 42 --timeout 2`. The service is single-threaded and binds only to loopback; it is a teaching/demo service, not a production network service.

Automated loopback tests are in `tests/phase2/test_query_service.py`. The latest rerun passed 3/3 in `evidence/bonus/hadoop_streaming/final_tcp_regression.log`; the user-supplied terminal capture is `evidence/bonus/screenshots/tcp_query_tests.png`. Earlier build/test logs remain at `evidence/bonus/query_build.log` and `evidence/bonus/query_tests.log`. These tests use a tiny graph and do not benchmark full-dataset service startup.

## Second MapReduce analysis: top-k PageRank

Because the brief leaves the extension unspecified, the selected analysis is top-k PageRank vertices from node-state TSV output produced by the existing Phase 3 preparation/iteration workflow. `topk_mapper.py` validates each row and emits one common key with rank and ID. Hadoop groups that key at the reducer; `topk_reducer.py` validates values, resolves duplicate vertex rows by retaining their maximum rank, sorts descending by rank with ascending ID as a deterministic tie-breaker, and emits the requested K. Empty input and K=0 produce empty output. Malformed rows fail with a diagnostic.

Run the actual Hadoop LocalJobRunner with `scripts/phase3/run_topk.sh INPUT.tsv K OUTPUT.tsv --local`; it uses project-local pinned Hadoop 3.4.2 JARs and Java 17. A separate `--pipeline` mode runs mapper, sort, and reducer directly. Cluster mode is available with `STREAMING_JAR` and `--hadoop`; it uses one reducer because global top-k requires a global selection stage. The latest LocalJobRunner suite passed 4/4, and the expected fixture output matched (7 mapper outputs, 7 reducer inputs, 3 reducer outputs). Cluster mode was not run; no Hadoop cluster was available. See `evidence/bonus/hadoop_streaming/final_hadoop_topk_regression.log`, `topk_localjobrunner_verified.tsv`, and the user-supplied captures `evidence/bonus/screenshots/topk_integration_tests.png` and `topk_localjobrunner_output.png`.

The existing PageRank LocalJobRunner integration suite passed 2/2; the latest output is `evidence/bonus/hadoop_streaming/final_hadoop_pagerank_regression.log`. Dependency provenance and hashes are in `evidence/bonus/hadoop_streaming/environment_verified.txt`. Neither this suite nor top-k tests establish distributed HDFS/YARN execution.
