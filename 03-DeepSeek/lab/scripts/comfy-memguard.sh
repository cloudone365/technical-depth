#!/usr/bin/env bash
# comfy-memguard: keep the Spark responsive while ComfyUI runs next to the LLMs.
#
# The GB10's 128 GB is one pool shared by the GPU, the OS and every pod, and there is no
# swap: when it runs out the box freezes instead of killing a process. ComfyUI keeps models
# and earlier results cached, so "available" drifts down while you generate. This watchdog
# checks MemAvailable every few seconds and steps in, gently first:
#
#   available < SOFT (20 GiB)  ComfyUI idle   → POST /free (unload models + cache), drop file cache
#   available < HARD (12 GiB)                 → POST /interrupt (cancel the running job), then free
#   available < KILL ( 6 GiB)                 → stop ComfyUI (its python process only)
#
# It never touches the LLM pods. A freed ComfyUI reloads its model on the next prompt.
#
#   sudo scripts/comfy-memguard.sh install     # systemd service, starts now and at boot
#   scripts/comfy-memguard.sh status           # service state + last actions
#   sudo scripts/comfy-memguard.sh uninstall
#   sudo scripts/comfy-memguard.sh run         # foreground (what the service runs)
#   DRY_RUN=1 scripts/comfy-memguard.sh run    # log what it would do, do nothing
set -euo pipefail

SOFT_GIB=${SOFT_GIB:-20}
HARD_GIB=${HARD_GIB:-12}
KILL_GIB=${KILL_GIB:-6}
INTERVAL=${INTERVAL:-5}          # seconds between checks
COOLDOWN=${COOLDOWN:-60}         # seconds between two frees (a free takes a moment to show)
COMFY=${COMFY:-http://127.0.0.1:8188}
MEMINFO=${MEMINFO:-/proc/meminfo}
DRY_RUN=${DRY_RUN:-0}
# The ComfyUI process itself: its command line STARTS with python. A looser 'main.py --listen'
# also matches the tmux server that launched it, and killing that ends every tmux session.
MATCH='^[^ ]*python[0-9.]* main\.py --listen'
UNIT=/etc/systemd/system/comfy-memguard.service

log() { echo "$(date '+%F %T') avail=${avail:-?}GiB $*"; }
act() { if [[ $DRY_RUN == 1 ]]; then log "DRY-RUN would: $*"; else "$@"; fi; }

avail_gib() { awk '/^MemAvailable:/ {printf "%d", $2/1048576}' "$MEMINFO"; }
comfy_up() { curl -sf -m 2 "$COMFY/queue" >/dev/null; }
comfy_busy() {   # a job is running or queued
  curl -sf -m 2 "$COMFY/queue" | python3 -c \
    'import json,sys; q=json.load(sys.stdin); sys.exit(0 if q.get("queue_running") or q.get("queue_pending") else 1)'
}
comfy_free() {
  curl -sf -m 10 -X POST "$COMFY/free" -H 'Content-Type: application/json' \
    -d '{"unload_models": true, "free_memory": true}' >/dev/null || true
}
comfy_interrupt() { curl -sf -m 5 -X POST "$COMFY/interrupt" >/dev/null || true; }
drop_cache() { sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || log "drop_caches needs root (skipped)"; }

run() {
  avail=$(avail_gib)
  log "start: soft<${SOFT_GIB} hard<${HARD_GIB} kill<${KILL_GIB} GiB, every ${INTERVAL}s, comfy=$COMFY"
  local last_free=0 now
  while true; do
    avail=$(avail_gib); now=$(date +%s)
    if (( avail < KILL_GIB )); then
      if pgrep -f "$MATCH" >/dev/null; then
        log "KILL: below ${KILL_GIB} GiB, stopping ComfyUI"
        act pkill -f "$MATCH"; sleep 5
        pgrep -f "$MATCH" >/dev/null && act pkill -9 -f "$MATCH"
        act drop_cache
      fi
    elif (( avail < HARD_GIB )) && comfy_up; then
      if (( now - last_free >= COOLDOWN )); then
        if comfy_busy; then log "HARD: cancelling the running ComfyUI job"; act comfy_interrupt; sleep 2; fi
        log "HARD: freeing ComfyUI models and the file cache"
        act comfy_free; act drop_cache; last_free=$now
      fi
    elif (( avail < SOFT_GIB )) && comfy_up && (( now - last_free >= COOLDOWN )); then
      if comfy_busy; then
        : # let the current image finish; the next check frees it when idle
      else
        log "SOFT: ComfyUI idle, freeing its models and the file cache"
        act comfy_free; act drop_cache; last_free=$now
      fi
    fi
    [[ ${ONCE:-0} == 1 ]] && return 0
    sleep "$INTERVAL"
  done
}

case "${1:-}" in
  run) run ;;
  install)
    [[ $EUID == 0 ]] || { echo "run with sudo"; exit 1; }
    cat > "$UNIT" <<EOF
[Unit]
Description=Free ComfyUI memory before the Spark runs out (comfy-memguard)
After=network-online.target

[Service]
Environment=SOFT_GIB=$SOFT_GIB HARD_GIB=$HARD_GIB KILL_GIB=$KILL_GIB INTERVAL=$INTERVAL
ExecStart=$(readlink -f "$0") run
Restart=always
RestartSec=5
# keep the watchdog itself alive when memory is tight
OOMScoreAdjust=-900
Nice=-5

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload && systemctl enable --now comfy-memguard
    systemctl --no-pager status comfy-memguard | head -5 ;;
  uninstall)
    [[ $EUID == 0 ]] || { echo "run with sudo"; exit 1; }
    systemctl disable --now comfy-memguard 2>/dev/null || true
    rm -f "$UNIT"; systemctl daemon-reload; echo "removed" ;;
  status)
    systemctl --no-pager is-active comfy-memguard || true
    journalctl -u comfy-memguard --no-pager -n 15 -o cat ;;
  *) sed -n '2,20p' "$0"; exit 1 ;;
esac
