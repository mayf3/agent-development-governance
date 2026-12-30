#!/usr/bin/env bash
# Graceful drain-and-restart for ai.agentcore.runtime (paired with Lean 4 Module 17).
# Waits until inflightTurns == 0 (checking real turn-recovery-v3.json reserved/armed
# states AND scheduler jobs.json active occurrences) before bootout/bootstrap,
# preventing RESTART_LOST_FENCE traps.
set -euo pipefail

DRY_RUN=0
FORCE=0
WAIT_SEC=120
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --force) FORCE=1 ;;
    --wait=*) WAIT_SEC="${arg#--wait=}" ;;
  esac
done

PLIST="$HOME/Library/LaunchAgents/ai.agentcore.runtime.altpath9.plist"
UID_NUM="$(id -u)"
LABEL="$(python3 - "$PLIST" << 'PY'
import plistlib, sys
with open(sys.argv[1], "rb") as f:
    print(plistlib.load(f).get("Label", "ai.agentcore.runtime"))
PY
)"

check_inflight() {
  python3 - << 'PY'
import json, os, sys

inflight = []

tr_path = os.path.expanduser("~/.local/services/agent-core/control/turn-recovery-v3.json")
if not os.path.exists(tr_path):
    print("FATAL: turn-recovery-v3.json missing — refusing to assume inflightTurns=0 (fail-closed)", file=sys.stderr)
    print("999")
    sys.exit(0)
with open(tr_path, encoding="utf-8") as f:
    d = json.load(f)
for r in d.get("records", []):
    if r.get("settledAtWallMs") is not None:
        continue
    if (
        r.get("state") == "reserved"
        or r.get("recoveryState") == "reserved"
        or r.get("fenceState") == "armed"
        or (r.get("state") == "pending" and r.get("promptWriteAttempted") is True)
    ):
        inflight.append(
            f"turn:{r.get('agentId')}:g{r.get('processGeneration')}:s{r.get('turnSeq')}:{r.get('state')}/{r.get('fenceState')}"
        )

jobs_path = os.path.expanduser("~/.local/services/agent-core/scheduler/jobs.json")
if os.path.exists(jobs_path):
    with open(jobs_path, encoding="utf-8") as f:
        jd = json.load(f)
    for occ in jd.get("occurrences", []):
        st = occ.get("status") or occ.get("state")
        if st in ("admitted", "running"):
            inflight.append(f"occ:{occ.get('occurrenceId')}:{st}")

print(len(inflight))
for x in inflight[:10]:
    print("  inflight:", x, file=sys.stderr)
PY
}

elapsed=0
while true; do
  cnt="$(check_inflight)"
  if [ "$cnt" -eq 0 ]; then
    echo "[drain] inflightTurns=0 — safe to restart (label=$LABEL)."
    break
  fi
  if [ "$elapsed" -ge "$WAIT_SEC" ]; then
    if [ "$FORCE" -eq 1 ]; then
      echo "[drain] timeout (${WAIT_SEC}s) with inflight=$cnt; --force specified, proceeding."
      break
    fi
    echo "[drain] ABORT: $cnt inflight turn(s)/occurrence(s) still active after ${WAIT_SEC}s. Re-run later or pass --force." >&2
    exit 2
  fi
  echo "[drain] waiting for $cnt inflight item(s) to finish (${elapsed}/${WAIT_SEC}s)..."
  sleep 3
  elapsed=$((elapsed + 3))
done

if [ "$DRY_RUN" -eq 1 ]; then
  echo "[dry-run] would bootout gui/$UID_NUM/$LABEL & bootstrap $PLIST, then run startup_preflight_check.py"
  exit 0
fi

launchctl bootout "gui/$UID_NUM/$LABEL" 2>/dev/null || true
sleep 2
launchctl bootstrap "gui/$UID_NUM" "$PLIST"
sleep 8
python3 "$(dirname "$0")/startup_preflight_check.py"
