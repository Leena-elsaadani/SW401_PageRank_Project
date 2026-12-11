#!/usr/bin/env bash
# Phase 2 entry point for the scaling experiments (owned by the scaling workstream).
#
# Usage: scripts/phase2/run_scaling.sh <strong|weak|all> [extra runner args]
#   strong  fixed-size MPI 1/2/4/8 + Phase 1 sequential/OpenMP comparison
#   weak    ~constant edges per rank, MPI 1/2/4/8
#   all     strong then weak (built once)
# See benchmarks/phase2/scaling/README.md for details and options.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCALING_DIR="${ROOT_DIR}/benchmarks/phase2/scaling"

mode="${1:-}"
[[ $# -gt 0 ]] && shift
case "${mode}" in
  strong) exec "${SCALING_DIR}/run_strong_scaling.sh" "$@" ;;
  weak)   exec "${SCALING_DIR}/run_weak_scaling.sh" "$@" ;;
  all)
    "${SCALING_DIR}/run_strong_scaling.sh" "$@"
    SKIP_BUILD=1 exec "${SCALING_DIR}/run_weak_scaling.sh" "$@"
    ;;
  *) sed -n '2,9p' "${BASH_SOURCE[0]}"; exit 2 ;;
esac
