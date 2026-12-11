#!/usr/bin/env bash
# Build and run the MPI PageRank correctness tests (Phase 2, Member 2).
#
# Usage: tests/phase2/mpi_pagerank/run_tests.sh [process counts...]   (default: 1 2 3 4)
#
# 1. Unit/correctness suite (test_mpi_pagerank.cpp) at every process count:
#    MPI vs Phase 1 sequential PageRank on dangling, isolated, self-loop,
#    cross-partition, random, N<P, empty and iteration-capped graphs.
# 2. CLI contract check of build/phase2/mpi_pagerank (the executable used by the
#    Phase 2 scaling scripts): required key=value lines, converged=true,
#    rank_sum ~ 1 and max_abs_difference <= 1e-12 against the sequential solver.
#
# Environment: MPICXX (default mpic++), MPIRUN (default mpirun),
#              MPIRUN_ARGS (default --oversubscribe when supported).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
BUILD_DIR="${ROOT_DIR}/build/phase2"
MPICXX="${MPICXX:-mpic++}"
MPIRUN="${MPIRUN:-mpirun}"
PROCESS_COUNTS=("$@")
[[ ${#PROCESS_COUNTS[@]} -eq 0 ]] && PROCESS_COUNTS=(1 2 3 4)

if [[ -z "${MPIRUN_ARGS+x}" ]]; then
  # Open MPI refuses more ranks than cores unless told otherwise; MPICH has no such flag.
  if "${MPIRUN}" --oversubscribe -np 1 true >/dev/null 2>&1; then
    MPIRUN_ARGS="--oversubscribe"
  else
    MPIRUN_ARGS=""
  fi
fi
read -r -a launcher_args <<<"${MPIRUN_ARGS}"

mkdir -p "${BUILD_DIR}"
common_sources=(
  "${ROOT_DIR}/src/mpi/pagerank/mpi_pagerank.cpp"
  "${ROOT_DIR}/src/mpi/partitioning/partitioner.cpp"
  "${ROOT_DIR}/src/sequential/graph.cpp"
  "${ROOT_DIR}/src/sequential/pagerank.cpp"
)
includes=(-I "${ROOT_DIR}/src/sequential" -I "${ROOT_DIR}/src/mpi/partitioning" -I "${ROOT_DIR}/src/mpi/pagerank")

echo "== building test_mpi_pagerank and mpi_pagerank"
"${MPICXX}" -std=c++17 -O3 -Wall -Wextra "${common_sources[@]}" \
  "${ROOT_DIR}/tests/phase2/mpi_pagerank/test_mpi_pagerank.cpp" "${includes[@]}" \
  -o "${BUILD_DIR}/test_mpi_pagerank"
"${MPICXX}" -std=c++17 -O3 -Wall -Wextra "${common_sources[@]}" \
  "${ROOT_DIR}/src/mpi/pagerank/main.cpp" "${includes[@]}" \
  -o "${BUILD_DIR}/mpi_pagerank"

status=0
for np in "${PROCESS_COUNTS[@]}"; do
  echo "== correctness suite, P=${np}"
  if ! "${MPIRUN}" "${launcher_args[@]}" -np "${np}" "${BUILD_DIR}/test_mpi_pagerank" \
      "${ROOT_DIR}/tests/data/tiny_graph.txt"; then
    status=1
  fi
done

check_cli() {
  local np="$1" output key
  output="$("${MPIRUN}" "${launcher_args[@]}" -np "${np}" "${BUILD_DIR}/mpi_pagerank" \
    --graph "${ROOT_DIR}/tests/data/tiny_graph.txt" --damping 0.85 --tol 1e-10 --max-iter 300 --verify)"
  for key in processes nodes edges iterations error converged rank_sum solver_seconds max_abs_difference; do
    grep -q "^${key}=" <<<"${output}" || { echo "missing key ${key}"; return 1; }
  done
  grep -q "^processes=${np}$" <<<"${output}" || { echo "processes != ${np}"; return 1; }
  grep -q "^converged=true$" <<<"${output}" || { echo "not converged"; return 1; }
  python3 - "${output}" <<'EOF'
import sys
values = dict(line.split("=", 1) for line in sys.argv[1].splitlines() if "=" in line)
assert abs(float(values["rank_sum"]) - 1.0) <= 1e-12, values["rank_sum"]
assert float(values["max_abs_difference"]) <= 1e-12, values["max_abs_difference"]
print(f"   iterations={values['iterations']} error={values['error']} "
      f"rank_sum={values['rank_sum']} max_abs_difference={values['max_abs_difference']}")
EOF
}

for np in "${PROCESS_COUNTS[@]}"; do
  echo "== CLI contract check, P=${np}"
  if check_cli "${np}"; then echo "PASS cli_contract (P=${np})"; else echo "FAIL cli_contract (P=${np})"; status=1; fi
done

if [[ ${status} -eq 0 ]]; then echo "== ALL MPI PAGERANK TESTS PASSED"; else echo "== MPI PAGERANK TESTS FAILED"; fi
exit ${status}
