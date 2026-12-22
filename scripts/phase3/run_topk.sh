#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
if [[ $# -lt 3 ]]; then
  echo "Usage: $0 INPUT.tsv K OUTPUT.tsv [--local | --pipeline | --hadoop]" >&2
  exit 2
fi
input="$1"; k="$2"; output="$3"; mode="${4:---local}"
[[ -f "$input" ]] || { echo "Input not found: $input" >&2; exit 2; }
[[ "$k" =~ ^[0-9]+$ ]] || { echo "K must be a nonnegative integer" >&2; exit 2; }
mkdir -p "$(dirname "$output")"
mapper="$ROOT/src/hadoop/topk_mapper.py"
reducer="$ROOT/src/hadoop/topk_reducer.py"
if [[ "$mode" == "--pipeline" ]]; then
  tmp="${output}.tmp.$$"
  trap 'rm -f "$tmp"' EXIT
  python3 "$mapper" < "$input" | LC_ALL=C sort -t $'\t' -k1,1 | python3 "$reducer" "$k" > "$tmp"
  mv "$tmp" "$output"
elif [[ "$mode" == "--local" ]]; then
  jars="$ROOT/build/hadoop-lib"
  [[ -f "$jars/hadoop-streaming-3.4.2.jar" ]] || {
    echo "Pinned Hadoop 3.4.2 LocalJobRunner JARs missing; see scripts/phase3/setup_local.sh" >&2; exit 2;
  }
  java_cmd="${JAVA:-java}"
  work="$(mktemp -d "$ROOT/build/phase3/topk-local.XXXXXX")"
  trap 'rm -rf "$work"' EXIT
  "$java_cmd" -cp "$jars/*" org.apache.hadoop.streaming.HadoopStreaming \
    -D mapreduce.framework.name=local -D fs.defaultFS=file:/// \
    -D mapreduce.job.name=PageRank-topk -D mapreduce.job.reduces=1 \
    -files "$mapper,$reducer" -mapper "python3 $(basename "$mapper")" \
    -reducer "python3 $(basename "$reducer") $k" \
    -input "$(realpath "$input")" -output "$work/output"
  part="$(find "$work/output" -maxdepth 1 -type f -name 'part-*' -print -quit)"
  [[ -n "$part" && -f "$part" ]] || { echo "Hadoop Streaming produced no reducer part file" >&2; exit 1; }
  tmp="${output}.tmp.$$"
  cp "$part" "$tmp"
  mv "$tmp" "$output"
elif [[ "$mode" == "--hadoop" ]]; then
  : "${STREAMING_JAR:?Set STREAMING_JAR to the Hadoop Streaming jar}"
  command -v hadoop >/dev/null || { echo "hadoop command not found" >&2; exit 2; }
  hadoop jar "$STREAMING_JAR" -D mapreduce.job.reduces=1 \
    -files "$mapper,$reducer" \
    -input "$input" -output "$output" \
    -mapper "python3 $(basename "$mapper")" \
    -reducer "python3 $(basename "$reducer") $k"
else
  echo "Mode must be --local or --hadoop" >&2; exit 2
fi
