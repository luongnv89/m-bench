#!/usr/bin/env bash
# Offline AI for Apple Silicon Macs: a llama.cpp router on 127.0.0.1, off by default.
# offline/mac-setup.sh installs this file and links it as ai-on, ai-off and ai-status.
#
#   ai-on            start the router and load the coding model (Qwen4-35B-A3B)
#   ai-on decide     load the decision model (Kev-4B)
#   ai-on all        load both
#   ai-off           stop everything and free the memory
#   ai-off decide    unload the decision model only
#   ai-status        show what is running and how much memory is wired
#
# Overrides, read when the router starts: AI_CTX, AI_PORT, AI_IDLE_SECONDS.
# Permanent values live in the `settings` file next to the installed script.
# Guide: docs/MAC-OFFLINE.md. Must run on macOS's own /bin/bash 3.2.
set -euo pipefail

HOST=127.0.0.1   # not configurable on purpose: the server has no API key
QWEN="ggml-org/Qwen4-35B-A3B-GGUF:Q4_K_M"
KEV="ggml-org/Kev-4B-GGUF:Q4_K_M"

die() { echo "ai: $*" >&2; exit 1; }

self=${BASH_SOURCE[0]}
while [ -L "$self" ]; do
  link=$(readlink "$self")
  case "$link" in
    /*) self=$link ;;
    *)  self=$(dirname "$self")/$link ;;
  esac
done
DIR=$(cd "$(dirname "$self")" && pwd -P)
SETTINGS="$DIR/settings"
INI="$DIR/models.ini"
PIDF="$DIR/router.pid"   # "<pid> <port>"
LOG="$DIR/router.log"

setting() {  # $1 = key, $2 = default
  local value=""
  [ ! -f "$SETTINGS" ] || value=$(sed -n "s/^$1=//p" "$SETTINGS" | tail -n 1)
  printf '%s' "${value:-$2}"
}

number() {  # $1 = name, $2 = value
  case "$2" in ''|*[!0-9]*) die "$1 must be a whole number, got '$2'" ;; esac
}

# llama.cpp's own lookup order, so that both sides always read the same cache.
default_hub() {
  if   [ -n "${LLAMA_CACHE:-}" ];           then printf '%s' "$LLAMA_CACHE"
  elif [ -n "${HF_HUB_CACHE:-}" ];          then printf '%s' "$HF_HUB_CACHE"
  elif [ -n "${HUGGINGFACE_HUB_CACHE:-}" ]; then printf '%s' "$HUGGINGFACE_HUB_CACHE"
  elif [ -n "${HF_HOME:-}" ];               then printf '%s' "$HF_HOME/hub"
  elif [ -n "${XDG_CACHE_HOME:-}" ];        then printf '%s' "$XDG_CACHE_HOME/huggingface/hub"
  else printf '%s' "$HOME/.cache/huggingface/hub"
  fi
}

PORT=${AI_PORT:-$(setting AI_PORT 9931)}
CTX=${AI_CTX:-$(setting AI_CTX 65536)}
IDLE=${AI_IDLE_SECONDS:-$(setting AI_IDLE_SECONDS 1800)}
HUB=$(setting AI_HUB "$(default_hub)")
export LLAMA_CACHE="$HUB"

# --- model files -----------------------------------------------------------

quant_files() {  # $1 = folder, $2 = quant; a missing folder is not an error
  { find "$1" -name "*$2*.gguf" 2>/dev/null || true; } | sort
}

# Prints ok | absent | partial | moved. `llama-server --cache-list` is not enough:
# it lists a model as soon as one of its shards exists.
model_state() {
  local repo=${1%%:*} quant=${1##*:} base ref first name total i
  base="$HUB/models--${repo%%/*}--${repo#*/}"
  [ -f "$base/refs/main" ] || { echo absent; return 0; }
  ref=$(cat "$base/refs/main")
  first=$(quant_files "$base/snapshots/$ref" "$quant" | head -n 1)
  if [ -z "$first" ]; then
    # Another tool moved refs/main to a newer revision without fetching its files.
    if [ -n "$(quant_files "$base/snapshots" "$quant")" ]; then
      echo moved
    else
      echo absent
    fi
    return 0
  fi
  name=${first%-*-of-*.gguf}
  if [ "$name" = "$first" ]; then
    if [ -s "$first" ]; then echo ok; else echo partial; fi
    return 0
  fi
  total=${first##*-of-}; total=${total%.gguf}
  i=1
  while [ "$i" -le "$((10#$total))" ]; do
    [ -s "$name-$(printf '%05d' "$i")-of-$total.gguf" ] || { echo partial; return 0; }
    i=$((i + 1))
  done
  echo ok
}

require_model() {
  case "$(model_state "$1")" in
    ok) ;;
    moved) die "$1 is on disk, but its refs/main points to a revision that is not.
    See 'refs/main moved' in docs/MAC-OFFLINE.md, or go online and run mac-setup.sh install." ;;
    *) die "$1 is not fully downloaded in $HUB.
    Go online and run mac-setup.sh install." ;;
  esac
}

# --- router ----------------------------------------------------------------

api() {  # $1 = path, the rest = curl options; never through a proxy
  local path=$1; shift
  curl -sf --noproxy '*' "$@" "http://$HOST:$PORT$path"
}

port_open() { (exec 3<>"/dev/tcp/$HOST/$1") 2>/dev/null; }

router_pid() {  # prints the pid; checks the command line because pids get reused
  local pid port
  [ -f "$PIDF" ] || return 1
  read -r pid port < "$PIDF" || return 1
  case "$(ps -ww -p "$pid" -o command= 2>/dev/null)" in
    *"--models-preset $INI"*) printf '%s' "$pid" ;;
    *) return 1 ;;
  esac
}

# A running router keeps the port it started with, whatever AI_PORT says now.
use_running_port() {
  local _pid port
  if router_pid >/dev/null; then
    read -r _pid port < "$PIDF"
    PORT=$port
  fi
}

write_ini() {
  cat > "$INI" <<INI
version = 1
; written by every ai-on; edit $SETTINGS instead
; sections are named after the Hugging Face cache IDs: other names list each model twice
[*]
ngl = all
flash-attn = on
poll = 0
parallel = 1
sleep-idle-seconds = $IDLE

[$QWEN]
c = $CTX
cache-type-k = q8_0
cache-type-v = q8_0

[$KEV]
c = 8192
INI
}

start_router() {
  local pid i
  if router_pid >/dev/null; then
    if [ -n "${AI_CTX:-}${AI_IDLE_SECONDS:-}${AI_PORT:-}" ]; then
      echo "note: already running, so AI_* overrides are ignored (ai-off first)" >&2
    fi
    return 0
  fi
  # Checked only here, so that a typo in settings cannot break ai-off.
  number AI_PORT "$PORT"; number AI_CTX "$CTX"; number AI_IDLE_SECONDS "$IDLE"
  command -v llama-server >/dev/null || die "llama-server not found (brew install llama.cpp)"
  ! port_open "$PORT" || die "port $PORT is already in use by another program (set AI_PORT)"
  write_ini
  # nohup survives closing the terminal; nothing is ever registered with launchd.
  # --cors-origins localhost stops web pages in your browser from using the server.
  nohup llama-server --host "$HOST" --port "$PORT" --cors-origins localhost \
    --models-preset "$INI" --no-models-autoload --models-max 2 --offline \
    > "$LOG" 2>&1 < /dev/null &
  pid=$!
  echo "$pid $PORT" > "$PIDF"
  i=0
  while [ "$i" -lt 60 ]; do
    if api /health -m 2 >/dev/null 2>&1; then return 0; fi
    kill -0 "$pid" 2>/dev/null || { rm -f "$PIDF"; die "the router exited; see $LOG"; }
    sleep 0.5
    i=$((i + 1))
  done
  stop_router >/dev/null || true
  die "the router did not answer on port $PORT; see $LOG"
}

# The router and the model processes it started. The first pgrep finds a router
# whose pid file was lost.
all_pids() {
  local pid
  for pid in $(router_pid || pgrep -f -- "--models-preset $INI" || true); do
    echo "$pid"
    pgrep -P "$pid" || true
  done
}

# TERM, wait, then KILL.
stop_router() {
  local pids p i
  pids=$(all_pids)
  for p in $pids; do kill "$p" 2>/dev/null || true; done
  for p in $pids; do
    i=0
    while kill -0 "$p" 2>/dev/null; do
      if [ "$i" -eq 40 ]; then kill -9 "$p" 2>/dev/null || true; fi
      [ "$i" -lt 50 ] || { echo "ai: process $p does not stop" >&2; return 1; }
      sleep 0.5
      i=$((i + 1))
    done
  done
  rm -f "$PIDF"
}

model_status() {  # loaded, loading, unloaded, sleeping, missing or unreachable
  local json
  json=$(api /models -m 5 2>/dev/null) || { echo unreachable; return 0; }
  printf '%s' "$json" | python3 -c '
import json, sys
for model in json.load(sys.stdin).get("data", []):
    if model.get("id") == sys.argv[1]:
        status = model.get("status")
        print(status.get("value") if isinstance(status, dict) else status)
        break
else:
    print("missing")' "$1"
}

# Only a real request wakes a sleeping model; /models/load answers "already running".
wake() {
  local path body
  if [ "$1" = "$KEV" ]; then
    path=/v1/systemone
    body='{"model":"'$1'","state":"ready","questions":{"q":{"type":"choice","instructions":"Ready?","criteria":{"yes":null,"no":null}}}}'
  else
    path=/v1/chat/completions
    body='{"model":"'$1'","messages":[{"role":"user","content":"hi"}],"max_tokens":1}'
  fi
  api "$path" -m 300 -H 'Content-Type: application/json' -d "$body" >/dev/null
}

load() {
  local start=$SECONDS state
  state=$(model_status "$1")
  case "$state" in
    loaded) echo "$1: already loaded"; return 0 ;;
    sleeping)
      printf '%s: waking up' "$1"
      wake "$1" || { echo; die "$1 did not wake up; see $LOG"; }
      echo " ... ready in $((SECONDS - start)) s"
      return 0 ;;
  esac
  require_model "$1"
  printf '%s: loading' "$1"
  if [ "$state" != loading ]; then
    api /models/load -m 10 -H 'Content-Type: application/json' -d "{\"model\":\"$1\"}" >/dev/null ||
      { echo; die "the load request for $1 failed; see $LOG"; }
  fi
  while [ $((SECONDS - start)) -lt 600 ]; do
    case "$(model_status "$1")" in
      loaded) echo " ... ready in $((SECONDS - start)) s"; return 0 ;;
      loading) ;;
      *) echo; die "$1 failed to load; see $LOG" ;;
    esac
    printf '.'
    sleep 1
  done
  echo
  die "$1 is still not loaded after 10 minutes; see $LOG"
}

# Weights and KV cache are Metal-resident, so they show up as wired pages, not in RSS.
wired() {
  vm_stat | awk '/page size of/ {size = $8} /Pages wired/ {printf "%.1f", $NF * size / 1073741824}'
}

# --- commands --------------------------------------------------------------

cmd_on() {
  local ram
  [ -f "$SETTINGS" ] || die "not installed; run offline/mac-setup.sh install"
  case "${1:-}" in
    "")     require_model "$QWEN"; start_router; use_running_port; load "$QWEN" ;;
    decide) require_model "$KEV"; start_router; use_running_port; load "$KEV" ;;
    all)
      ram=$(($(sysctl -n hw.memsize) / 1073741824))
      if [ "$ram" -lt 48 ]; then
        echo "note: both models together wire about 27.5 of your $ram GiB; close heavy apps" >&2
      fi
      require_model "$QWEN"; require_model "$KEV"
      start_router; use_running_port; load "$QWEN"; load "$KEV" ;;
    *) die "usage: ai-on [decide|all]" ;;
  esac
  echo "router: http://$HOST:$PORT (this Mac only) - $(wired) GiB wired - ai-off to stop"
}

cmd_off() {
  use_running_port
  case "${1:-}" in
    "") ;;
    decide)
      router_pid >/dev/null || { echo "not running"; return 0; }
      if api '/models/unload?wait=1' -m 30 -H 'Content-Type: application/json' \
          -d "{\"model\":\"$KEV\"}" >/dev/null; then
        echo "$KEV: unloaded"
      else
        echo "$KEV: was not loaded"
      fi
      return 0 ;;
    *) die "usage: ai-off [decide]" ;;
  esac
  stop_router
  echo "stopped - $(wired) GiB wired (macOS alone keeps about 3)"
}

cmd_status() {
  local pid
  use_running_port
  if pid=$(router_pid); then
    echo "offline AI: on, router pid $pid, http://$HOST:$PORT"
    echo "  coding    $QWEN: $(model_status "$QWEN")"
    echo "  decision  $KEV: $(model_status "$KEV")"
  else
    echo "offline AI: off"
    if pgrep -x llama-server >/dev/null; then
      echo "  note: a llama-server that ai-on did not start is running"
    fi
  fi
  echo "  memory    $(wired) GiB wired (macOS alone keeps about 3)"
}

# Machine-readable helpers for mac-setup.sh.
cmd_info() {
  case "${1:-}" in
    models) echo "$QWEN"; echo "$KEV" ;;
    state)  model_state "$2" ;;
    hub)    echo "$HUB" ;;
    port)   use_running_port; echo "$PORT" ;;
    ctx)    echo "$CTX" ;;
    wired)  wired ;;
    pids)   all_pids ;;
    *) die "unknown info '${1:-}'" ;;
  esac
}

name=$(basename "$0")
case "$name" in
  ai-on|ai-off|ai-status) command=${name#ai-} ;;
  *) command=${1:-help}; [ $# -eq 0 ] || shift ;;
esac
case "$command" in
  on|off|status|info) "cmd_$command" "$@" ;;
  *) sed -n '2,14s/^# \{0,1\}//p' "$self" ;;
esac
