#!/usr/bin/env bash
# Offline AI on an Apple Silicon Mac: a local coding model and a local decision model
# served by llama.cpp on 127.0.0.1. Off by default; nothing is started at login.
#
#   offline/mac-setup.sh install     check the Mac, get llama.cpp and the models, add ai-on/ai-off/ai-status
#   offline/mac-setup.sh self-test   load each model, measure speed and memory, print pass/fail
#   offline/mac-setup.sh uninstall   remove the commands (the models stay)
#
# Options:
#   --dry-run         install, uninstall: print what would happen and change nothing
#   --prefix DIR      where the commands go (default ~/.local, so ~/.local/bin/ai-on)
#   --ctx N           install: context size of the coding model (default: from this Mac's RAM)
#   --port N          install: port of the local server (default 9931)
#   --force           install: continue on a Mac with less than 32 GB
#   --all             self-test: also measure with both models loaded (~27.5 GiB)
#   --delete-models   uninstall: also delete both downloaded models, after a confirmation
#   --yes             uninstall: skip that confirmation
#
# Guide: docs/MAC-OFFLINE.md. Must run on macOS's own /bin/bash 3.2.
set -euo pipefail

MIN_BUILD=13368   # oldest llama.cpp build this setup was tested with (1.2.0)
MIN_RAM_GIB=32
SRC=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/ai.sh

usage() { sed -n '2,20s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; }
die() { echo "mac-setup: $*" >&2; exit 1; }
bad_usage() { echo "mac-setup: $*" >&2; echo "see: offline/mac-setup.sh --help" >&2; exit 2; }
say() { printf '  %-10s %s\n' "$1" "$2"; }

# Every change goes through run, so --dry-run cannot miss one.
changed=0
run() {
  changed=1
  if [ "$dry_run" = 1 ]; then echo "  would run: $*"; else "$@"; fi
}

command=""
dry_run=0
prefix="$HOME/.local"
ctx=""
port=""
force=0
both=0
delete_models=0
yes=0

while [ $# -gt 0 ]; do
  case "$1" in
    install|self-test|uninstall)
      [ -z "$command" ] || bad_usage "one command at a time"
      command=$1 ;;
    --dry-run) dry_run=1 ;;
    --force) force=1 ;;
    --all) both=1 ;;
    --delete-models) delete_models=1 ;;
    --yes) yes=1 ;;
    --prefix|--ctx|--port)
      [ $# -ge 2 ] || bad_usage "$1 needs a value"
      case "$1" in
        --prefix) prefix=$2 ;;
        *) case "$2" in ''|*[!0-9]*) bad_usage "$1 needs a whole number" ;; esac
           if [ "$1" = --ctx ]; then ctx=$2; else port=$2; fi ;;
      esac
      shift ;;
    -h|--help) usage; exit 0 ;;
    *) bad_usage "unknown argument '$1'" ;;
  esac
  shift
done
if [ -z "$command" ]; then
  [ "$dry_run" = 1 ] || { usage; exit 2; }
  command=install
fi
[ "$command" != self-test ] || [ "$dry_run" = 0 ] || bad_usage "self-test has no --dry-run"

# One spelling per folder, or the links of an earlier install would look foreign.
canonical() {
  local dir=$1 rest=""
  case "$dir" in /*) ;; *) dir="$PWD/$dir" ;; esac
  while [ ! -d "$dir" ]; do
    rest="/$(basename "$dir")$rest"
    dir=$(dirname "$dir")
  done
  dir=$(cd "$dir" 2>/dev/null && pwd -P) || die "cannot open $dir"
  printf '%s' "${dir%/}$rest"
}
prefix=$(canonical "$prefix")

BIN="$prefix/bin"
SHARE="$prefix/share/m-bench-offline"
PAYLOAD="$SHARE/ai.sh"
SETTINGS="$SHARE/settings"

info() { /bin/bash "$SRC" info "$@"; }        # the checkout's copy
installed() { /bin/bash "$PAYLOAD" "$@"; }    # the installed copy

# --- install ---------------------------------------------------------------

llama_build() {  # prints 0 when llama-server is missing or its version is unreadable
  local out build
  out=$(llama-server --version 2>&1) || out=""
  build=$(printf '%s\n' "$out" |
    sed -n -e 's/^version:.*(build \([0-9][0-9]*\).*/\1/p' -e 's/^version: \([0-9][0-9]*\) (.*/\1/p' |
    head -n 1)
  echo "${build:-0}"
}

model_dir() {  # $1 = models folder, $2 = model ID
  local repo=${2%%:*}
  printf '%s' "$1/models--${repo%%/*}--${repo#*/}"
}

# GiB still to download, rounded up; $1 = models folder, $2 = model ID. An interrupted
# download resumes, so its files count. Other revisions and quants do not.
missing_gib() {
  local size=3 have dir ref
  case "$2" in *Qwen4*) size=31 ;; esac
  dir=$(model_dir "$1" "$2")
  ref=$(cat "$dir/refs/main" 2>/dev/null || true)
  have=$( {
    find -L "$dir/snapshots/${ref:-none}" -name "*${2##*:}*.gguf" -exec du -skL {} + 2>/dev/null || true
    find "$dir/blobs" -name '*.downloadInProgress' -exec du -sk {} + 2>/dev/null || true
  } | awk '{kib += $1} END {print int(kib / 1048576)}')
  if [ "$have" -ge "$size" ]; then echo 1; else echo $((size - have)); fi
}

free_gib() {  # free space on the volume that holds $1, which may not exist yet
  local dir=$1
  while [ ! -d "$dir" ]; do dir=$(dirname "$dir"); done
  df -Pk "$dir" | awk 'NR == 2 {print int($4 / 1048576)}'
}

check_mac() {
  local ram
  [ "$(uname -s)" = Darwin ] || die "this setup is for macOS; on other hosts see SERVING.md"
  [ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = 1 ] || die "this setup needs Apple Silicon"
  ram=$(($(sysctl -n hw.memsize) / 1073741824))
  say Mac "$(sysctl -n machdep.cpu.brand_string), $ram GiB, macOS $(sw_vers -productVersion)"
  if [ "$ram" -lt "$MIN_RAM_GIB" ]; then
    [ "$force" = 1 ] || die "Qwen4-35B-A3B needs a Mac with $MIN_RAM_GIB GB; this one has $ram (--force to try anyway)"
    echo "  warning: $ram GiB is below the $MIN_RAM_GIB GB floor; expect swapping or a failed load" >&2
  fi
  # On 32 GB, 64K leaves room for both models. 128K wires ~1 GiB more (measured on 32 GB);
  # nothing above 32 GB has been measured.
  default_ctx=65536
  if [ "$ram" -ge 48 ]; then default_ctx=131072; fi
  both_advice="ai-on all wires ~29 GiB and should fit (not measured on a $ram GiB Mac)"
  if [ "$ram" -lt 48 ]; then both_advice="ai-on all is tight (~27.5 of $ram GiB): close heavy apps first"; fi
}

# Refuse before downloading anything if a command name belongs to someone else.
check_links() {
  local name
  for name in ai-on ai-off ai-status; do
    if [ -e "$BIN/$name" ] || [ -L "$BIN/$name" ]; then
      [ "$(readlink "$BIN/$name" || true)" = "$PAYLOAD" ] ||
        die "$BIN/$name exists and is not from this setup; move it away or use --prefix"
    fi
  done
}

install_llama() {
  local build
  command -v brew >/dev/null || die "Homebrew is required: https://brew.sh"
  build=$(llama_build)
  if [ "$build" -ge "$MIN_BUILD" ]; then
    say llama.cpp "build $build, ok"
    return 0
  fi
  say llama.cpp "build $build, need $MIN_BUILD or newer"
  if [ -n "$(brew list --versions llama.cpp 2>/dev/null || true)" ]; then
    run brew upgrade llama.cpp
  else
    run brew install llama.cpp
  fi
  [ "$dry_run" = 0 ] || return 0
  hash -r
  build=$(llama_build)
  [ "$build" -ge "$MIN_BUILD" ] ||
    die "$(command -v llama-server || echo llama-server) is still build $build; is another copy earlier in PATH?"
}

# Complete models are never looked up online: that alone can move refs/main to a
# revision that is not on disk, and then the model no longer loads.
install_models() {
  local model state gib free need=0 missing=""
  for model in $(info models); do
    state=$(LLAMA_CACHE="$hub" info state "$model")
    if [ "$state" = ok ]; then
      say model "$model: already downloaded"
    else
      gib=$(missing_gib "$hub" "$model")
      say model "$model: $state, download up to $gib GiB"
      missing="$missing $model"
      need=$((need + gib))
    fi
  done
  [ -n "$missing" ] || return 0
  free=$(free_gib "$hub")
  say disk "$free GiB free, $need GiB to download"
  [ "$free" -ge $((need + 10)) ] || die "not enough disk space: need $((need + 10)) GiB free for $hub"
  for model in $missing; do
    # Without --no-mmproj, Qwen4 also gets a vision file that takes extra memory.
    run env LLAMA_CACHE="$hub" llama download -hf "$model" --no-mmproj
    [ "$dry_run" = 1 ] || [ "$(LLAMA_CACHE="$hub" info state "$model")" = ok ] ||
      die "$model is still incomplete; run install again to resume"
  done
}

write_settings() {
  cat > "$SETTINGS" <<EOF
# Read by ai-on when the router starts. AI_* environment variables win over this file.
AI_CTX=$1
AI_PORT=$2
AI_IDLE_SECONDS=$3
AI_HUB=$4
EOF
}

setting() { sed -n "s/^$1=//p" "$SETTINGS" 2>/dev/null | tail -n 1; }

install_commands() {
  local name old_ctx old_port old_idle old_hub
  old_ctx=$(setting AI_CTX || true)
  old_port=$(setting AI_PORT || true)
  old_idle=$(setting AI_IDLE_SECONDS || true)
  old_hub=$(setting AI_HUB || true)
  # Values you edited survive a second install; only an explicit option replaces them.
  ctx=${ctx:-${old_ctx:-$default_ctx}}
  port=${port:-${old_port:-9931}}

  [ -d "$BIN" ] || run mkdir -p "$BIN"
  [ -d "$SHARE" ] || run mkdir -p "$SHARE"
  if ! cmp -s "$SRC" "$PAYLOAD"; then
    run cp "$SRC" "$PAYLOAD"
    run chmod 755 "$PAYLOAD"
  fi
  if [ "$ctx|$port|$hub" != "$old_ctx|$old_port|$old_hub" ]; then
    run write_settings "$ctx" "$port" "${old_idle:-1800}" "$hub"
  fi
  for name in ai-on ai-off ai-status; do
    [ -L "$BIN/$name" ] || run ln -s "$PAYLOAD" "$BIN/$name"
  done
  say commands "$BIN/ai-on, ai-off, ai-status (context $ctx, port $port)"
}

cmd_install() {
  echo "Offline AI setup"
  check_mac
  check_links
  python3 -c '' 2>/dev/null || die "python3 is required: xcode-select --install"
  install_llama
  hub=$(setting AI_HUB || true)   # a second install keeps the folder of the first
  hub=${hub:-$(info hub)}
  install_models
  install_commands
  echo
  if [ "$dry_run" = 1 ]; then
    echo "Dry run: nothing was changed."
    return 0
  fi
  if [ "$changed" = 1 ]; then echo "Installed. Nothing is running."; else echo "Already installed; nothing changed."; fi
  case ":$PATH:" in
    *":$BIN:"*) ;;
    *) echo "Add $BIN to your PATH to use the commands by name." ;;
  esac
  echo "Start: ai-on    stop: ai-off    check: offline/mac-setup.sh self-test"
  echo "Memory: $both_advice"
  echo "Pi: not configured by this script; the steps are in docs/MAC-OFFLINE.md"
}

# --- self-test -------------------------------------------------------------

failures=0
results=""
result() {  # $1 = PASS, FAIL or info, $2 = check, $3 = measured, $4 = reference
  local line
  [ "$1" != FAIL ] || failures=$((failures + 1))
  line=$(printf '%-5s %-28s %-26s %s' "$1" "$2" "$3" "${4:-}")
  results="$results$line
"
}

# A new ~4K-token prompt every time, so that the prompt cache cannot help.
chat_request() {
  python3 - "$1" <<'PY'
import json, random, sys
words = "apple river stone cloud table green seven light paper north window yellow".split()
prompt = " ".join(random.choice(words) for _ in range(4000))
prompt += "\nIgnore the words above. Write a Python function that merges two sorted lists, and explain it."
print(json.dumps({"model": sys.argv[1], "max_tokens": 256, "temperature": 0,
                  "messages": [{"role": "user", "content": prompt}]}))
PY
}

post() {  # $1 = path; the body comes from stdin
  curl -sf --noproxy '*' -m 300 -H 'Content-Type: application/json' -d @- "http://127.0.0.1:$test_port$1"
}

measure_chat() {  # $1 = label, $2 = reference speed, $3 = reference memory
  local out
  if out=$(chat_request "$coding" | post /v1/chat/completions | python3 -c '
import json, sys
t = json.load(sys.stdin)["timings"]
assert t["predicted_n"] > 0
print("%.1f tok/s|%.0f tok/s (%d tokens)" % (t["predicted_per_second"], t["prompt_per_second"], t["prompt_n"]))'
  ); then
    result PASS "$1: generation" "${out%%|*}" "$2"
    result info "$1: prompt" "${out##*|}" "510-630 tok/s"
  else
    result FAIL "$1: generation" "no answer" "$2"
  fi
  result info "$1: wired memory" "$(installed info wired) GiB" "$3"
}

ask_decision() {
  local choice
  choice=$(printf '%s' '{"model":"'"$decision"'","state":"The build failed: a semicolon is missing.",
    "questions":{"q":{"type":"choice","instructions":"Did the build pass?","criteria":{"yes":null,"no":null}}}}' |
    post /v1/systemone | python3 -c 'import json, sys; print(json.load(sys.stdin)["answers"]["q"]["choice"])') || choice="no answer"
  if [ "$choice" = no ]; then
    result PASS "decision: answer" "$choice" "no"
  else
    result FAIL "decision: answer" "$choice" "no"
  fi
}

check_loopback() {  # every listening socket of the router and its model processes
  local pids sockets
  pids=$(installed info pids | paste -sd , -)
  sockets=""   # without a pid, lsof would list every program on this Mac
  if [ -n "$pids" ]; then
    sockets=$(lsof -nP -a -p "$pids" -iTCP -sTCP:LISTEN -Fn 2>/dev/null | sed -n 's/^n//p' || true)
  fi
  if [ -z "$sockets" ]; then
    result FAIL "$1: listens locally" "no listening socket found" "127.0.0.1 only"
  elif printf '%s\n' "$sockets" | grep -qv '^127\.0\.0\.1:'; then
    result FAIL "$1: listens locally" "$(printf '%s' "$sockets" | tr '\n' ' ')" "127.0.0.1 only"
  else
    result PASS "$1: listens locally" "127.0.0.1 only" "127.0.0.1 only"
  fi
}

load_model() {  # $1 = label, $2 = reference; the rest are ai-on arguments
  local label=$1 reference=$2 start=$SECONDS
  shift 2
  if installed on "$@"; then
    result PASS "$label: load" "$((SECONDS - start)) s" "$reference"
  else
    result FAIL "$label: load" "failed" "$reference"
    return 1
  fi
}

check_off() {  # $1 = label
  local pids pid left
  pids=$(installed info pids)
  installed off || true
  left=$(installed info pids | tr '\n' ' ')
  for pid in $pids; do
    if kill -0 "$pid" 2>/dev/null; then left="$left $pid"; fi
  done
  if [ -n "$left" ]; then
    result FAIL "$1: ai-off" "still running: $left" "no process, closed port"
  elif (exec 3<>"/dev/tcp/127.0.0.1/$test_port") 2>/dev/null; then
    result FAIL "$1: ai-off" "port $test_port still open" "no process, closed port"
  else
    result PASS "$1: ai-off" "no process, closed port" "no process, closed port"
  fi
}

check_login() {
  local found
  found=$( {
    launchctl list 2>/dev/null || true
    ls "$HOME/Library/LaunchAgents" /Library/LaunchAgents /Library/LaunchDaemons 2>/dev/null || true
  } | grep -iE 'llama[.-]cpp|llama-server|m-bench-offline' | tr '\n' ' ' || true)
  if [ -z "$found" ]; then
    result PASS "nothing starts at login" "no launchd entry" "no launchd entry"
  else
    result FAIL "nothing starts at login" "$found" "no launchd entry"
  fi
}

cmd_self_test() {
  local models baseline
  [ -x "$PAYLOAD" ] || die "not installed under $prefix; run install first"
  [ -z "$(installed info pids)" ] || die "the offline AI is running; run ai-off first"
  models=$(info models)
  coding=$(printf '%s\n' "$models" | sed -n 1p)
  decision=$(printf '%s\n' "$models" | sed -n 2p)
  test_port=$(installed info port)
  trap 'installed off >/dev/null 2>&1 || true' EXIT
  trap 'exit 130' INT TERM

  baseline=$(installed info wired)
  if load_model coding "7-31 s"; then
    check_loopback coding
    measure_chat coding "42-45 tok/s" "~24 GiB at 64K"
    if [ "$both" = 1 ] && load_model "both" "~5 s" decide; then
      measure_chat "both" "38-41 tok/s" "~27.5 GiB at 64K"
    fi
  fi
  check_off coding
  if load_model decision "1-5 s" decide; then
    check_loopback decision
    ask_decision
    result info "decision: wired memory" "$(installed info wired) GiB" "~7 GiB"
  fi
  check_off decision
  check_login

  echo
  echo "Self-test: $(sysctl -n machdep.cpu.brand_string), $(($(sysctl -n hw.memsize) / 1073741824)) GiB," \
    "llama.cpp build $(llama_build), context $(installed info ctx)"
  echo "Reference: M1 Max, 32 GiB, build 13368. Speed is for comparison only; it never fails the test."
  echo "Wired before the test: $baseline GiB"
  echo
  printf '%-5s %-28s %-26s %s\n' "" CHECK MEASURED REFERENCE
  printf '%s' "$results"
  echo
  if [ "$failures" -gt 0 ]; then echo "FAILED: $failures check(s)"; exit 1; fi
  echo "PASSED"
}

# --- uninstall -------------------------------------------------------------

delete_model_files() {
  local hub=$1 model dir found="" answer
  for model in $(info models); do
    dir=$(model_dir "$hub" "$model")
    if [ -d "$dir" ]; then
      found="$found $model"
      say delete "$dir ($(du -sh "$dir" | awk '{print $1}'), every file of this repo)"
    fi
  done
  [ -n "$found" ] || { say models "none in $hub"; return 0; }
  if [ "$dry_run" = 0 ] && [ "$yes" = 0 ]; then
    printf 'Delete these folders? Type yes: '
    read -r answer || answer=""
    [ "$answer" = yes ] || { echo "Kept the models."; return 0; }
  fi
  for model in $found; do
    run rm -rf "$(model_dir "$hub" "$model")"
  done
}

cmd_uninstall() {
  local name file hub pids
  hub=$(setting AI_HUB || true)
  hub=${hub:-$(info hub)}
  echo "Removing the offline AI commands from $prefix"
  if [ -x "$PAYLOAD" ]; then
    pids=$(installed info pids) || die "cannot tell whether the offline AI is running; nothing was removed"
    if [ -n "$pids" ]; then run /bin/bash "$PAYLOAD" off; fi
  fi
  for name in ai-on ai-off ai-status; do
    if [ -L "$BIN/$name" ] && [ "$(readlink "$BIN/$name")" = "$PAYLOAD" ]; then run rm "$BIN/$name"; fi
  done
  for file in ai.sh settings models.ini router.pid router.log; do
    if [ -e "$SHARE/$file" ]; then run rm "$SHARE/$file"; fi
  done
  if [ -d "$SHARE" ]; then
    run rmdir "$SHARE" || echo "  kept $SHARE: it holds files this setup did not create" >&2
  fi
  if [ "$delete_models" = 1 ]; then
    delete_model_files "$hub"
  else
    say models "kept in $hub (--delete-models removes them)"
  fi
  say llama.cpp "kept (brew uninstall llama.cpp removes it)"
  if [ "$dry_run" = 1 ]; then echo "Dry run: nothing was changed."; fi
}

case "$command" in
  install) cmd_install ;;
  self-test) cmd_self_test ;;
  uninstall) cmd_uninstall ;;
esac
