#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-thinking}"
BIN="/tmp/llama.cpp-qwen4/build/bin/llama-server"
MODEL="/home/montimage/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
PORT="${QWEN4_PORT:-8803}"

common=(
  --model "$MODEL"
  --host 127.0.0.1
  --port "$PORT"
  --alias qwen4-35b-a3b-ud-q4kxl
  --ctx-size 131072
  --load-mode mmap
  --lazy-mode on
  -ot per_layer_token_embd=CPU
  --n-gpu-layers all
  --spec-type draft-mtp
  --spec-draft-n-max 2
  --reasoning-format deepseek
  --jinja
  --no-webui
  --metrics
  --threads 20
)

case "$MODE" in
  thinking|on)
    exec "$BIN" "${common[@]}" \
      --reasoning on \
      --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0.0 --presence-penalty 0.0
    ;;
  nonthinking|off)
    exec "$BIN" "${common[@]}" \
      --reasoning off \
      --temp 0.7 --top-p 0.8 --top-k 20 --min-p 0.0 --presence-penalty 1.5
    ;;
  *)
    echo "usage: $0 [thinking|nonthinking]" >&2
    exit 2
    ;;
esac
