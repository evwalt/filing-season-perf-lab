#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
profile=${1:-dev}
case "$profile" in
  dev) port=5086; environment=Development; configuration=Debug ;;
  perf) port=5087; environment=Production; configuration=Release ;;
  *) echo 'usage: scripts/dev_up.sh [dev|perf]' >&2; exit 2 ;;
esac
state="${FILING_STATE:-$PWD/.local/$profile}"
port=${FILING_PORT:-$port}
mkdir -p "$state"
dotnet=${DOTNET:-$(command -v dotnet || printf '%s/.dotnet/dotnet' "$HOME")}
if [[ ${BUILD:-1} == 1 ]]; then
  "$dotnet" build src/Intake -c "$configuration"
fi
dll="${FILING_DLL:-$PWD/src/Intake/bin/$configuration/net10.0/Intake.dll}"
if ! mkdir "$state/start.lock"; then
  echo "Stop the running $profile instance before restarting it." >&2
  exit 1
fi
export DOTNET_HOSTBUILDER__RELOADCONFIGONCHANGE=false
export FILING_INSTANCE="$(python3 -c 'import uuid; print(uuid.uuid4().hex)')"
echo "$FILING_INSTANCE" > "$state/api.token"
export ASPNETCORE_ENVIRONMENT="$environment" ASPNETCORE_URLS="http://127.0.0.1:$port"
export FILING_DB="${FILING_DB:-$state/filing.db}"
export Logging__LogLevel__Default=Warning
nohup "$PWD/scripts/serve.sh" "$state" "$dotnet" "$dll" > "$state/server.log" 2>&1 < /dev/null &
supervisor=$!
for ((attempt=0; attempt<150; attempt++)); do
  if ! kill -0 "$supervisor" 2>/dev/null; then break; fi
  if curl --silent --fail --max-time 1 -D - -o /dev/null "$ASPNETCORE_URLS/health" |
       grep -iFq "X-Lab-Instance: $FILING_INSTANCE"; then
    echo "$profile API ready on $ASPNETCORE_URLS (PID $(cat "$state/api.pid"))"
    exit 0
  fi
  sleep .1
done
tail -30 "$state/server.log" >&2
"$PWD/scripts/dev_down.sh" "$profile"
exit 1
