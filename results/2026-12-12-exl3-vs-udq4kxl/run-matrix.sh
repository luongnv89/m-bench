#!/usr/bin/env bash
# Run the 4-config matrix used by results/2026-12-04-qwen4-gguf so the two
# quantizations are directly comparable: one-shot `all` and `agentic-hard`,
# each with thinking OFF and ON, 2 samples.
#
#   ./run-matrix.sh <base-url> <model> <label-prefix> <out-dir>
set -euo pipefail
BASE_URL="${1:?base url}"; MODEL="${2:?model}"; PREFIX="${3:?label prefix}"; OUT="${4:?out dir}"
mkdir -p "$OUT"
cd "$(cd "$(dirname "$0")/../.." && pwd)"

run() {  # name, extra args...
  local name="$1"; shift
  echo "=== $name  ($(date +%H:%M:%S)) ==="
  ./bench run --suite "$SUITE" --samples 2 --concurrency 4 \
      --base-url "$BASE_URL" --model "$MODEL" \
      --label "$PREFIX-$name" --out "$OUT/$PREFIX-$name.json" "$@" \
      2>&1 | tee -a "$OUT/$PREFIX-$name.log"
}

SUITE=all
run think-off
run think-on --thinking --max-tokens 16000

SUITE=agentic-hard
run agentic-off
run agentic-on --thinking --max-tokens 10000

echo "=== matrix done ($(date +%H:%M:%S)) ==="
