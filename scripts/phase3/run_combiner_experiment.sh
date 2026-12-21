#!/usr/bin/env bash
set -euo pipefail
exec "$(dirname "$0")/run_streaming.sh" "$@" --combiner both
