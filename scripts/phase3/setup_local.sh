#!/usr/bin/env bash
# Isolated Linux local runner. No cluster configuration or system install.
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build/hadoop-lib
python3 -m pip install --prefix "$PWD/build/mpi" mpich==5.0.3
python3 -m pip install --target build/deps jdk4py==17.0.9.2
cd build/hadoop-lib
for artifact in org/apache/hadoop/hadoop-{client-api,client-runtime,streaming}/3.4.2 \
    org/slf4j/slf4j-{api,simple}/1.7.36 commons-logging/commons-logging/1.3.4 \
    commons-cli/commons-cli/1.9.0 commons-io/commons-io/2.18.0 org/apache/commons/commons-lang3/3.18.0; do
    base=${artifact%/*}
    file="${base##*/}-${artifact##*/}.jar"
    curl -fsSL --retry 3 "https://repo.maven.apache.org/maven2/$artifact/$file" -o "$file"
done
sha256sum -c ../../scripts/phase3/local-jars.sha256
