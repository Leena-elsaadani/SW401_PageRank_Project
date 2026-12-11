#!/usr/bin/env bash
# Weak scaling: one input per process count with ~constant edges per MPI rank.
# Inputs are vertex-prefix induced subgraphs generated deterministically by
# make_weak_scaling_datasets (nested subsets, not random samples or shards).
#
# Usage: benchmarks/phase2/scaling/run_weak_scaling.sh [extra runner args]
# Environment:
#   WEAK_SOURCE              source edge list (default: data/processed/livejournal_clean.txt)
#   WEAK_EDGES_PER_PROCESS   edges per rank (default: 2000000, i.e. 16M edges at P=8).
#                            The default fits a 16 GiB machine while every rank still
#                            loads the whole input graph before partitioning. Use
#                            "auto" for source_edges / 8 (full LiveJournal at P=8).
#   WEAK_DIR                 where generated inputs go (default: data/samples/weak_scaling)
#   REGENERATE=1             rebuild the inputs even if a manifest exists
# Results: results/phase2/scaling/weak/<run_id>/, plots: plots/phase2/scaling/weak/<run_id>/
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
SCALING_DIR="${ROOT_DIR}/benchmarks/phase2/scaling"
PYTHON="${PYTHON:-python3}"
WEAK_SOURCE="${WEAK_SOURCE:-${ROOT_DIR}/data/processed/livejournal_clean.txt}"
WEAK_DIR="${WEAK_DIR:-${ROOT_DIR}/data/samples/weak_scaling}"
WEAK_EDGES_PER_PROCESS="${WEAK_EDGES_PER_PROCESS:-2000000}"
PREFIX="livejournal_weak_${WEAK_EDGES_PER_PROCESS}epp"
manifest="${WEAK_DIR}/${PREFIX}_manifest.json"

if [[ "${SKIP_BUILD:-0}" != "1" ]]; then
  "${SCALING_DIR}/benchmark_mpi.sh"
fi

if [[ ! -f "${manifest}" || "${REGENERATE:-0}" == "1" ]]; then
  mkdir -p "${WEAK_DIR}"
  generator_args=(--input "${WEAK_SOURCE}" --output-dir "${WEAK_DIR}" --prefix "${PREFIX}"
                  --processes 1,2,4,8)
  if [[ "${WEAK_EDGES_PER_PROCESS}" != "auto" ]]; then
    generator_args+=(--edges-per-process "${WEAK_EDGES_PER_PROCESS}")
  fi
  "${ROOT_DIR}/build/phase2/make_weak_scaling_datasets" "${generator_args[@]}"
fi

exec "${PYTHON}" "${SCALING_DIR}/scaling_runner.py" weak --manifest "${manifest}" "$@"
