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
  run report
  run errors --limit 3
  run tools list
  run tools call get_sync_status
  run tools call search_assets --args '{"query": "", "not_reporting": true, "limit": 3}'
  run tools call trigger_sync || true  # expected: write-gate refusal, exit 1
} 2>&1 | tee "$OUT"

echo "wrote $OUT"
