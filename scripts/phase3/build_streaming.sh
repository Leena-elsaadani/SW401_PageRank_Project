#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/phase3
for task in mapper combiner reducer prepare; do
    "${CXX:-g++}" -std=c++17 -O3 -Wall -Wextra -pedantic "src/hadoop/$task.cpp" -o "build/phase3/$task"
done
