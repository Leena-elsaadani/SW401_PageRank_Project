#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MPIEXEC="${MPIEXEC:-mpirun}"
NP="${NP:-4}"
GRAPH="${GRAPH:-${ROOT_DIR}/data/samples/livejournal_100MB.txt}"
HOSTFILE="${HOSTFILE:-${ROOT_DIR}/scripts/phase2/hostfile}"
PROGRAM="${ROOT_DIR}/build/phase2/mpi_pagerank"

usage() {
  cat <<'EOF'
Usage: scripts/phase2/run_mpi.sh [--verify] [-- <mpi_pagerank options>]
Environment: NP=1|2|4|8 GRAPH=<edge-list> MPIEXEC=mpirun HOSTFILE=<file>
Defaults run the 100 MiB sample on one host with four processes.
EOF
}
if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then usage; exit 0; fi
if [[ ! "${NP}" =~ ^[1-8]$ ]] || [[ ! "${NP}" =~ ^(1|2|4|8)$ ]]; then
  echo "NP must be one of 1, 2, 4, or 8 (got ${NP})" >&2; exit 2
fi
if [[ ! -r "${GRAPH}" ]]; then echo "Graph is not readable: ${GRAPH}" >&2; exit 2; fi
if [[ ! -x "${PROGRAM}" ]]; then
  echo "MPI executable is missing; build it with benchmarks/phase2/scaling/benchmark_mpi.sh" >&2
  exit 2
fi
if [[ ! -r "${HOSTFILE}" ]]; then echo "Hostfile is not readable: ${HOSTFILE}" >&2; exit 2; fi

if [[ "${1:-}" == "--" ]]; then shift; fi
extra=("$@")
export OMP_NUM_THREADS=1
exec "${MPIEXEC}" --hostfile "${HOSTFILE}" --oversubscribe -np "${NP}" \
  "${PROGRAM}" --graph "${GRAPH}" --damping 0.85 --tol 1e-6 --max-iter 100 "${extra[@]}"
