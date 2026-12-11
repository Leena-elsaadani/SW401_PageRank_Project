#!/usr/bin/env bash
# Build every executable the Phase 2 scaling experiments need, with one set of
# flags, and print the toolchain that produced them.
#
#   build/phase2/mpi_pagerank                MPI PageRank (Member 2's code)
#   build/phase2/performance_harness         Phase 1 sequential/OpenMP harness
#   build/phase2/make_weak_scaling_datasets  weak-scaling input generator
#
# Usage: benchmarks/phase2/scaling/benchmark_mpi.sh [--check] [--skip-mpi]
#   --check     only report the toolchain; build nothing
#   --skip-mpi  build only the non-MPI tools (useful before MPI is installed)
#
# Environment overrides:
#   MPICXX        MPI C++ wrapper (default: mpic++)
#   CXX           plain C++ compiler for non-MPI tools (default: g++)
#   OPT_FLAGS     optimisation flags shared by every build (default: -O3)
#   MPI_SOURCES   space-separated MPI sources, overriding auto-discovery
#   BUILD_DIR     output directory (default: build/phase2)
#
# The flags deliberately match Phase 1 (-std=c++17 -O3) so MPI, sequential and
# OpenMP timings are comparable. Changing OPT_FLAGS for one build and not the
# others invalidates the comparison.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
BUILD_DIR="${BUILD_DIR:-${ROOT_DIR}/build/phase2}"
MPICXX="${MPICXX:-mpic++}"
CXX="${CXX:-g++}"
OPT_FLAGS="${OPT_FLAGS:--O3}"
STD_FLAGS="-std=c++17"

check_only=0
skip_mpi=0
for arg in "$@"; do
  case "${arg}" in
    --check) check_only=1 ;;
    --skip-mpi) skip_mpi=1 ;;
    -h|--help) sed -n '2,22p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "Unknown argument: ${arg}" >&2; exit 2 ;;
  esac
done

report_toolchain() {
  echo "== toolchain"
  echo "cxx=$(command -v "${CXX}" || echo missing)"
  "${CXX}" --version 2>/dev/null | head -n1 | sed 's/^/cxx_version=/' || true
  if command -v "${MPICXX}" >/dev/null 2>&1; then
    echo "mpicxx=$(command -v "${MPICXX}")"
    "${MPICXX}" --version 2>/dev/null | head -n1 | sed 's/^/mpicxx_version=/' || true
  else
    echo "mpicxx=missing"
  fi
  if command -v mpirun >/dev/null 2>&1; then
    echo "mpirun=$(command -v mpirun)"
    mpirun --version 2>/dev/null | head -n1 | sed 's/^/mpirun_version=/' || true
  else
    echo "mpirun=missing"
  fi
  echo "logical_cpus=$(nproc)"
  echo "opt_flags=${OPT_FLAGS}"
}

mpi_missing_help() {
  cat >&2 <<'EOF'
MPI compiler not found. Install an MPI implementation, for example:
  Ubuntu/WSL : sudo apt install -y openmpi-bin libopenmpi-dev
  Fedora     : sudo dnf install -y openmpi openmpi-devel
               then: source /etc/profile.d/modules.sh && module load mpi/openmpi-x86_64
Or point MPICXX at an existing wrapper. Use --skip-mpi to build the other tools.
EOF
}

report_toolchain
if [[ "${check_only}" -eq 1 ]]; then
  exit 0
fi

mkdir -p "${BUILD_DIR}"

echo "== building performance_harness (Phase 1 sequential/OpenMP)"
"${CXX}" ${STD_FLAGS} ${OPT_FLAGS} -fopenmp \
  "${ROOT_DIR}/src/sequential/graph.cpp" \
  "${ROOT_DIR}/src/sequential/pagerank.cpp" \
  "${ROOT_DIR}/src/openmp/pagerank_omp.cpp" \
  "${ROOT_DIR}/benchmarks/performance_harness.cpp" \
  -I "${ROOT_DIR}/src/sequential" \
  -o "${BUILD_DIR}/performance_harness"

echo "== building make_weak_scaling_datasets"
"${CXX}" ${STD_FLAGS} ${OPT_FLAGS} -Wall -Wextra \
  "${ROOT_DIR}/benchmarks/phase2/scaling/make_weak_scaling_datasets.cpp" \
  -o "${BUILD_DIR}/make_weak_scaling_datasets"

if [[ "${skip_mpi}" -eq 1 ]]; then
  echo "== skipped mpi_pagerank (--skip-mpi)"
  exit 0
fi

if ! command -v "${MPICXX}" >/dev/null 2>&1; then
  mpi_missing_help
  exit 3
fi

if [[ -n "${MPI_SOURCES:-}" ]]; then
  read -r -a sources <<<"${MPI_SOURCES}"
else
  # Auto-discover: MPI PageRank + partitioning + common + the Phase 1 graph/
  # reference solver (needed by the partitioner and --verify). Empty files from
  # the Phase 2 skeleton are skipped so a half-merged tree gives a clear error.
  sources=()
  for file in "${ROOT_DIR}"/src/mpi/pagerank/*.cpp \
              "${ROOT_DIR}"/src/mpi/partitioning/*.cpp \
              "${ROOT_DIR}"/src/mpi/common/*.cpp \
              "${ROOT_DIR}/src/sequential/graph.cpp" \
              "${ROOT_DIR}/src/sequential/pagerank.cpp"; do
    [[ -s "${file}" ]] && sources+=("${file}")
  done
fi

if [[ ! -s "${ROOT_DIR}/src/mpi/pagerank/main.cpp" && -z "${MPI_SOURCES:-}" ]]; then
  cat >&2 <<'EOF'
src/mpi/pagerank/main.cpp is empty: the MPI PageRank driver (Member 2) is not
merged into this branch yet. Merge it, or set MPI_SOURCES explicitly.
See benchmarks/phase2/scaling/README.md for the CLI/output contract the
scaling scripts expect from the MPI executable.
EOF
  exit 4
fi

echo "== building mpi_pagerank from:"
printf '   %s\n' "${sources[@]#${ROOT_DIR}/}"
"${MPICXX}" ${STD_FLAGS} ${OPT_FLAGS} -Wall -Wextra \
  "${sources[@]}" \
  -I "${ROOT_DIR}" \
  -I "${ROOT_DIR}/src/sequential" \
  -I "${ROOT_DIR}/src/mpi/partitioning" \
  -I "${ROOT_DIR}/src/mpi/common" \
  -o "${BUILD_DIR}/mpi_pagerank"

echo "== done: ${BUILD_DIR}"
