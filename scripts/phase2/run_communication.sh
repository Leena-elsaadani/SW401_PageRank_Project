
#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

MPICXX="${MPICXX:-mpic++}"
MPIRUN="${MPIRUN:-mpirun}"

BUILD_DIR="${ROOT_DIR}/build/phase2"
RESULTS_DIR="${ROOT_DIR}/results/phase2/communication"

# Override these environment variables when changing experiment settings.
PING_PONG_SIZES="${PING_PONG_SIZES:-0,1,8,64,256,1024,4096,16384,65536,262144,1048576}"
PING_PONG_WARMUP="${PING_PONG_WARMUP:-100}"
PING_PONG_REPETITIONS="${PING_PONG_REPETITIONS:-1000}"

OVERLAP_SIZES="${OVERLAP_SIZES:-0,1,8,64,256,1024,4096,16384,65536,262144,1048576}"
OVERLAP_WARMUP="${OVERLAP_WARMUP:-20}"
OVERLAP_REPETITIONS="${OVERLAP_REPETITIONS:-100}"
COMPUTE_ITERATIONS="${COMPUTE_ITERATIONS:-1000000}"

mkdir -p "${BUILD_DIR}" "${RESULTS_DIR}"

echo "== Building Member 3 communication benchmarks =="

"${MPICXX}" -std=c++17 -O3 -Wall -Wextra -DOMPI_SKIP_MPICXX=1 \
    "${ROOT_DIR}/benchmarks/phase2/communication/ping_pong.cpp" \
    -o "${BUILD_DIR}/ping_pong"

"${MPICXX}" -std=c++17 -O3 -Wall -Wextra -DOMPI_SKIP_MPICXX=1 \
    "${ROOT_DIR}/benchmarks/phase2/communication/overlap.cpp" \
    -o "${BUILD_DIR}/overlap"

echo "== Running ping-pong benchmark =="

"${MPIRUN}" --oversubscribe -np 2 \
    "${BUILD_DIR}/ping_pong" \
    --sizes "${PING_PONG_SIZES}" \
    --warmup "${PING_PONG_WARMUP}" \
    --repetitions "${PING_PONG_REPETITIONS}" \
    --output "${RESULTS_DIR}/ping_pong.csv"

echo "== Running blocking/nonblocking overlap benchmark =="

"${MPIRUN}" --oversubscribe -np 2 \
    "${BUILD_DIR}/overlap" \
    --sizes "${OVERLAP_SIZES}" \
    --warmup "${OVERLAP_WARMUP}" \
    --repetitions "${OVERLAP_REPETITIONS}" \
    --compute-iterations "${COMPUTE_ITERATIONS}" \
    --output "${RESULTS_DIR}/overlap.csv"

echo "== Communication experiments completed =="
echo "Results saved in: ${RESULTS_DIR}"
