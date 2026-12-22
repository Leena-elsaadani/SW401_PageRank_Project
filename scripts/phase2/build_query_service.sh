#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="${1:-$ROOT/build/query/pagerank_query_server}"
mkdir -p "$(dirname "$OUT")"
"${CXX:-g++}" -std=c++17 -O2 -Wall -Wextra -Wpedantic \
  "$ROOT/src/sequential/graph.cpp" "$ROOT/src/sequential/pagerank.cpp" \
  "$ROOT/src/query/server.cpp" -o "$OUT"
echo "Built $OUT"
