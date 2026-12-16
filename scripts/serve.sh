#!/usr/bin/env bash
set -euo pipefail
state=$1
dotnet=$2
dll=$3
"$dotnet" "$dll" &
api=$!
echo "$api" > "$state/api.pid"
cleanup() {
  kill "$api" 2>/dev/null || true
  wait "$api" 2>/dev/null || true
  rm -f "$state/api.pid" "$state/api.token" "$state/stop.request"
  rmdir "$state/start.lock" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 0' TERM INT
while kill -0 "$api" 2>/dev/null; do
  if [[ -f "$state/stop.request" ]] && [[ $(cat "$state/stop.request") == "$FILING_INSTANCE" ]]; then
    exit 0
  fi
  sleep .25
done
wait "$api"
