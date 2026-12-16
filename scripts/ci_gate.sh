#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
repo=$PWD
export DOTNET=${DOTNET:-$(command -v dotnet || printf '%s/.dotnet/dotnet' "$HOME")}
export K6="${K6:-$repo/tools/k6}"
out="$repo/.local/ci"
mkdir -p "$out"
work=$(mktemp -d "$out/work.XXXXXXXX")
export FILING_STATE="$work/state"
export FILING_PORT=${FILING_PORT:-5087}
export BASE_URL="http://127.0.0.1:$FILING_PORT"
trap '"$repo/scripts/dev_down.sh" perf' EXIT
source_tree="$repo"
if [[ -n ${BASE_REF:-} ]] && git cat-file -e "$BASE_REF:src/Intake/Intake.csproj" 2>/dev/null; then
  mkdir "$work/baseline"
  git archive "$BASE_REF" | tar -x -C "$work/baseline"
  source_tree="$work/baseline"
else
  echo 'Bootstrapping the regression comparison with a second run of this revision.'
fi
"$DOTNET" build "$source_tree/src/Intake" -c Release
"$DOTNET" test tests/Intake.Tests -c Release

run_gate() {
  local name=$1 tree=$2
  mkdir -p "$out/$name"
  export FILING_DB="$work/$name.db"
  if [[ "$tree" == "$repo" ]]; then
    BUILD=0 scripts/dev_up.sh perf
  else
    # Use the current harness even when comparing with an older API revision.
    export FILING_DLL="$tree/src/Intake/bin/Release/net10.0/Intake.dll"
    BUILD=0 scripts/dev_up.sh perf
    unset FILING_DLL
  fi
  OUT="$out/$name" scripts/gate.sh
  local run_id="$name-$(python3 -c 'import uuid; print(uuid.uuid4().hex[:12])')"
  "$K6" run --quiet --log-format json --console-output "$out/$name/receipts.log" \
    -e MODE=ci -e "RUN_ID=$run_id" -e "SUMMARY=$out/$name/summary.json" perf/workload.js
  python3 scripts/verify_receipts.py "$FILING_DB" "$run_id" "$out/$name/receipts.log" \
    > "$out/$name/verification.json"
  scripts/dev_down.sh perf
}
run_gate baseline "$source_tree"
run_gate candidate "$repo"
python3 scripts/compare_baseline.py "$out/baseline/summary.json" "$out/candidate/summary.json" | tee "$out/comparison.txt"
