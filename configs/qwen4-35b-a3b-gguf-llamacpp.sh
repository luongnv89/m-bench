#!/usr/bin/env bash
# Qwen4-35B-A3B UD-Q4_K_XL on llama.cpp, behind the stable alias montimage-dgx-spark.
# Production adaptation of the measured benchmark configuration in
# m-bench/results/2026-12-04-qwen4-gguf/start-qwen4-llamacpp.sh.
#
# llama.cpp: 1.1.0-dev, commit 72a780e, CUDA 13.0/aarch64 build.
# The binary is installed outside the repository because the benchmark build tree
# was temporary; rebuild or replace it deliberately rather than depending on /tmp.
set -euo pipefail

BIN="${QWEN4_LLAMA_SERVER:-/home/montimage/.local/libexec/qwen4-llamacpp/llama-server}"
MODEL="${QWEN4_MODEL:-/home/montimage/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf}"
PORT="${QWEN4_PORT:-8801}"
CTX_SIZE="${QWEN4_CTX_SIZE:-262144}"
PARALLEL="${QWEN4_PARALLEL:-12}"
THREADS="${QWEN4_THREADS:-20}"

# The routed experts and ordinary layer weights are GPU-resident. The separate
# 10.73 GiB per-layer n-gram embedding tensor stays lazy/on CPU; putting it on
# the GPU is what made the model impossible to run beside the old endpoint, and
# putting all experts on CPU cost an order of magnitude in generation speed.
exec "${BIN}" \
  --model "${MODEL}" \
  --host 127.0.0.1 \
  --port "${PORT}" \
  --alias montimage-dgx-spark \
  --ctx-size "${CTX_SIZE}" \
  --parallel "${PARALLEL}" \
  --load-mode mmap \
  --lazy-mode on \
  -ot per_layer_token_embd=CPU \
  --n-gpu-layers all \
  --spec-type draft-mtp \
  --spec-draft-n-max 2 \
  --reasoning on \
  --reasoning-format deepseek \
  --jinja \
  --temp 1.0 \
  --top-p 0.95 \
  --top-k 20 \
  --min-p 0.0 \
  --presence-penalty 0.0 \
  --no-webui \
  --metrics \
  --threads "${THREADS}"
