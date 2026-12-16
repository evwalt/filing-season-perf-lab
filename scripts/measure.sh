#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mode=${1:?usage: scripts/measure.sh MODE [OUTPUT_DIR]}
case "$mode" in
  smoke) seconds=8 ;;
  ci) seconds=15 ;;
  load|jmeter|mobile) seconds=45 ;;
  soak) seconds=180 ;;
  spike) seconds=55 ;;
  step) seconds=100 ;;
  stress) seconds=108 ;;
  probe) seconds=${SECONDS_AT_RATE:-25} ;;
  *) echo "Unknown mode: $mode" >&2; exit 2 ;;
esac
target_rate=${TARGET_RATE:-120}
if [[ ! "$seconds" =~ ^[1-9][0-9]*$ || ! "$target_rate" =~ ^[1-9][0-9]*$ ]]; then
  echo 'Rate and duration must be positive integers.' >&2
  exit 2
fi
: "${K6:=$PWD/tools/k6}"
: "${JMETER:=$PWD/tools/jmeter}"
: "${PYTHON:=$PWD/.venv/bin/python}"
: "${COUNTERS:=$PWD/tools/dotnet-tools/dotnet-counters}"
: "${FILING_STATE:=$PWD/.local/perf}"
: "${FILING_DB:=$FILING_STATE/filing.db}"
export BASE_URL=${BASE_URL:-http://127.0.0.1:${FILING_PORT:-5087}}
export DOTNET_ROOT=${DOTNET_ROOT:-$HOME/.dotnet}
run_id="$mode-$(python3 -c 'import uuid; print(uuid.uuid4().hex[:12])')"
out=${2:-docs/results/raw/$run_id}
mkdir -p "$out"
out=$(cd "$out" && pwd)
if [[ -e "$out/run-id.txt" ]]; then
  echo "Use a new output directory." >&2
  exit 2
fi
echo "$run_id" > "$out/run-id.txt"
K6="$K6" OUT="$out" scripts/gate.sh > "$out/functional.log" 2>&1
host_pid=
counter_pid=
load_pid=
cleanup() {
  for pid in "${load_pid:-}" "${host_pid:-}" "${counter_pid:-}"; do
    if [[ -n "$pid" ]]; then kill "$pid" 2>/dev/null || true; fi
  done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
api_pid=$(cat "$FILING_STATE/api.pid")
server_lines=$(wc -l < "$FILING_STATE/server.log")
"$PYTHON" scripts/host_metrics.py "$out/host.csv" > "$out/host.log" 2>&1 &
host_pid=$!
collection_seconds=$((seconds + 7))
if [[ "$mode" == jmeter ]]; then collection_seconds=$((seconds + 25)); fi
counter_duration=$(printf '00:00:%02d:%02d' "$((collection_seconds / 60))" "$((collection_seconds % 60))")
"$COUNTERS" collect -p "$api_pid" --duration "$counter_duration" --format csv \
  --counters 'EventCounters\System.Runtime,EventCounters\Microsoft.AspNetCore.Hosting' \
  --output "$out/runtime.csv" > "$out/counters.log" 2>&1 &
counter_pid=$!
receipt="$out/receipts.log"
verification=()
load_rc=0
mobile_rc=0
sleep 2
case "$mode" in
  jmeter)
    receipt="$out/load.jtl"
    verification=(--jmeter)
    "$JMETER" -n -t perf/jmeter/load.jmx -l "$receipt" -j "$out/jmeter-engine.log" \
      -Jport="${FILING_PORT:-5087}" -JrunId="$run_id" -Jseconds="$seconds" -JperMinute="$((target_rate * 60))" \
      -Jsample_variables=filingId,year,cents -e -o "$out/dashboard" > "$out/runner.log" 2>&1 || load_rc=$?
    ;;
  *)
    selected="$mode"
    if [[ "$mode" == mobile ]]; then selected=load; fi
    "$K6" run --quiet --log-format json --console-output "$receipt" \
      -e "MODE=$selected" -e "SECONDS=$seconds" -e "RUN_ID=$run_id" \
      -e "SUMMARY=$out/summary.json" perf/workload.js > "$out/runner.log" 2>&1 &
    load_pid=$!
    if [[ "$mode" == mobile ]]; then
      sleep 5
      PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$PWD/tools/playwright}" \
        node perf/mobile.mjs "$out/mobile.json" > "$out/mobile.log" 2>&1 || mobile_rc=$?
    fi
    wait "$load_pid" || load_rc=$?
    load_pid=
    ;;
esac
echo "$load_rc" > "$out/runner.exit"
if [[ "$mode" == jmeter ]]; then
  printf 'offered_rps,seconds\n%s,%s\n' "$target_rate" "$seconds" > "$out/workload.csv"
fi
verification_rc=0
if [[ -f "$receipt" ]]; then
  "$PYTHON" scripts/verify_receipts.py "$FILING_DB" "$run_id" "$receipt" "${verification[@]+${verification[@]}}" \
    > "$out/verification.json" || verification_rc=$?
else
  echo "Runner did not create $receipt." >&2
  verification_rc=1
fi
tail -n "+$((server_lines + 1))" "$FILING_STATE/server.log" > "$out/server.log"
counter_rc=0
wait "$counter_pid" || counter_rc=$?
counter_pid=
if [[ "$counter_rc" != 0 || ! -s "$out/runtime.csv" || ! -s "$out/host.csv" ]] ||
   (( $(wc -l < "$out/runtime.csv") < 2 || $(wc -l < "$out/host.csv") < 2 )); then
  echo "Metric capture incomplete: $out" >&2
  exit 1
fi
echo "$mode: runner=$load_rc receipts=$verification_rc mobile=$mobile_rc ($out)"
if [[ "$load_rc" != 0 ]]; then exit "$load_rc"; fi
if [[ "$mobile_rc" != 0 ]]; then exit "$mobile_rc"; fi
exit "$verification_rc"
