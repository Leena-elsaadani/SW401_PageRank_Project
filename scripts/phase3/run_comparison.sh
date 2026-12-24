#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/phase3
common=(-std=c++17 -O3 src/sequential/{graph,pagerank}.cpp)
g++ "${common[@]}" -fopenmp src/openmp/pagerank_omp.cpp src/hadoop/baselines.cpp -o build/phase3/baselines
g++ "${common[@]}" -fopenmp src/openmp/pagerank_omp.cpp \
    src/threadpool/thread_pool.cpp src/threadpool/pagerank_threadpool.cpp \
    src/hadoop/native_export.cpp -o build/phase3/native_export
g++ "${common[@]}" src/hadoop/verify.cpp -o build/phase3/verify
scripts/phase3/build_streaming.sh
mpi=()
if command -v mpic++ && command -v mpirun; then
    mpic++ "${common[@]}" src/mpi/partitioning/partitioner.cpp src/mpi/pagerank/{mpi_pagerank,main}.cpp \
        -Isrc/sequential -Isrc/mpi/partitioning -Isrc/mpi/pagerank -o build/phase3/mpi
    mpi=(--mpi)
fi
python3 scripts/phase3/comparison.py "${mpi[@]}" "$@"
