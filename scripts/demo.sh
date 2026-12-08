#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PY:-.venv/bin/python}"
OUT="${OUT:-docs/demo-transcript.txt}"
export LOG_LEVEL="${LOG_LEVEL:-WARNING}"
mkdir -p "$(dirname "$OUT")"

run() {
  echo "\$ vermeer-sync $*"
  "$PY" -m vermeer_sync "$@"
  echo
}

{
  run probe --token-only
  run probe --path /health
  run status
  run sync
  run assets --limit 5
  run faults --limit 5
  run gaps --limit 5
  run samsara status
  run samsara preview
  run report
  run errors --limit 3
  run agent "How many assets are stored and did the last sync succeed?"
  run agent "Which assets are not reporting? Name one stored fault code with its description, and give one asset's engine hours and location."
} 2>&1 | tee "$OUT"

echo "wrote $OUT"
