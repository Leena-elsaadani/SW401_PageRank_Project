#!/usr/bin/env bash
# Strong scaling: fixed input, MPI with 1/2/4/8 processes, plus the Phase 1
# sequential and OpenMP (1/2/4/8 threads) runs on the same input and parameters.
#
# Usage: benchmarks/phase2/scaling/run_strong_scaling.sh [dataset] [extra runner args]
#   dataset defaults to data/samples/livejournal_100MB.txt
#   e.g.   run_strong_scaling.sh data/samples/livejournal_500MB.txt --repetitions 3
# Results: results/phase2/scaling/strong/<run_id>/, plots: plots/phase2/scaling/strong/<run_id>/
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SCALING_DIR="${ROOT_DIR}/benchmarks/phase2/scaling"
PYTHON="${PYTHON:-python3}"

dataset="${ROOT_DIR}/data/samples/livejournal_100MB.txt"
if [[ $# -gt 0 && "$1" != --* ]]; then
  dataset="$1"
  shift
fi

if [[ "${SKIP_BUILD:-0}" != "1" ]]; then
  "${SCALING_DIR}/benchmark_mpi.sh"
fi

exec "${PYTHON}" "${SCALING_DIR}/scaling_runner.py" strong --dataset "${dataset}" "$@"
