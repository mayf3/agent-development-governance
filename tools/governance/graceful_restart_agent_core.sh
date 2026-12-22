#!/usr/bin/env bash
# Graceful drain-and-restart wrapper for ai.agentcore.runtime.altpath9
# Enforces Module 17 (graceful_drain_creates_zero_restart_fences):
# Never SIGTERM/bootout while inflight turns are active unless --force is passed.
set -euo pipefail

DRY_RUN=0
FORCE=0
WAIT_SEC=60
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --force) FORCE=1 ;;
    --wait=*) WAIT_SEC="${arg#*=}" ;;
  esac
done

CONTROL_DIR="/Users/yanfenma/.local/services/agent-core/control"
PLIST="/Users/yanfenma/Library/LaunchAgents/ai.agentcore.runtime.altpath9.plist"
UID_NUM="$(id -u)"

check_inflight() {
  python3 - << 'PY'
import json, os, sys
p = "/Users/yanfenma/.local/services/agent-core/control/turn-recovery-v3.json"
if not os.path.exists(p):
    print("0")
    sys.exit(0)
with open(p) as f:
    d = json.load(f)
inflight = [
    f"{r.get('agentId')}:g{r.get('processGeneration')}:s{r.get('turnSeq')}"
    for r in d.get("records", [])
    if r.get("state") in ("admitted", "running", "in_flight") and r.get("settledAtWallMs") is None
]
print(len(inflight))
for x in inflight[:5]:
    print("  inflight:", x, file=sys.stderr)
PY
}

elapsed=0
while true; do
  cnt="$(check_inflight)"
  if [ "$cnt" -eq 0 ]; then
    echo "[drain] inflightTurns=0 — safe to restart."
    break
  fi
  if [ "$elapsed" -ge "$WAIT_SEC" ]; then
    if [ "$FORCE" -eq 1 ]; then
      echo "[drain] timeout (${WAIT_SEC}s) with inflight=$cnt; --force specified, proceeding."
      break
    fi
    echo "[drain] ABORT: $cnt inflight turn(s) still active after ${WAIT_SEC}s. Re-run later or pass --force." >&2
    exit 2
  fi
  echo "[drain] waiting for $cnt inflight turn(s) to finish (${elapsed}/${WAIT_SEC}s)..."
  sleep 3
  elapsed=$((elapsed + 3))
done

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[dry-run] would bootout & bootstrap $PLIST, then run startup_preflight_check.py"
  exit 0
fi

launchctl bootout "gui/$UID_NUM/ai.agentcore.runtime.altpath9" 2>/dev/null || true
sleep 2
launchctl bootstrap "gui/$UID_NUM" "$PLIST"
sleep 8
python3 "$(dirname "$0")/startup_preflight_check.py"
