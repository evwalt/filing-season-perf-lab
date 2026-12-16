#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${K6:=$PWD/tools/k6}"
: "${OUT:=.local/gate}"
mkdir -p "$OUT"
export BASE_URL=${BASE_URL:-http://127.0.0.1:${FILING_PORT:-5087}}
export RUN_ID="gate-$(python3 -c 'import uuid; print(uuid.uuid4().hex[:12])')"
"$K6" run --quiet -e "SUMMARY=$OUT/functional.json" perf/functional.js
