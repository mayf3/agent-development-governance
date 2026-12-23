#!/usr/bin/env python3
"""Enable MAIN_SESSION_RESET_V1 ({mode: 'daily', at: '04:00', timezone: 'Asia/Shanghai'})
for all agents in ~/.local/services/agent-core/agents.json.

IMPORTANT: Only run with --apply AFTER dsh-agent-core has deployed commit 48af886c2
(fix/wae-fresh-session-and-main-reset), because older agent-definition builds
reject unknown fields on agents[].
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import shutil

DEFAULT_AGENTS_JSON = Path("/Users/yanfenma/.local/services/agent-core/agents.json")
POLICY = {"mode": "daily", "at": "04:00", "timezone": "Asia/Shanghai"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents-json", type=Path, default=DEFAULT_AGENTS_JSON)
    parser.add_argument("--apply", action="store_true", help="Write changes atomically with backup")
    args = parser.parse_args()

    data = json.loads(args.agents_json.read_text(encoding="utf-8"))
    agents = data.get("agents", [])
    updated = 0
    for a in agents:
        if isinstance(a, dict) and a.get("mainSessionReset") != POLICY:
            a["mainSessionReset"] = dict(POLICY)
            updated += 1

    print(f"Target: {args.agents_json} | total_agents={len(agents)} | would_update={updated}")
    if not args.apply:
        print("Dry-run only. Re-run with --apply AFTER deploying dsh-agent-core 48af886c2.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = args.agents_json.with_name(f"{args.agents_json.name}.bak-{stamp}-pre-daily-reset")
    shutil.copy2(args.agents_json, bak)
    tmp = args.agents_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, args.agents_json)
    print(f"Applied daily 04:00 Asia/Shanghai mainSessionReset to {updated} agents (backup: {bak}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
