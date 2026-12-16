#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
profile=${1:-dev}
case "$profile" in dev|perf) ;; *) exit 2 ;; esac
state="${FILING_STATE:-$PWD/.local/$profile}"
[[ -d "$state/start.lock" ]] || exit 0
if [[ -f "$state/api.token" ]]; then
  cp "$state/api.token" "$state/stop.request"
fi
for ((attempt=0; attempt<150; attempt++)); do
  [[ -d "$state/start.lock" ]] || exit 0
  sleep .1
done
echo "API supervisor did not release $state/start.lock." >&2
exit 1
