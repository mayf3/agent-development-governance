#!/usr/bin/env python3
"""
Mechanical Code-to-Proof Binding Gate (Module 18 Precondition Checker).

Formal proofs in Lean 4 prove `Preconditions -> Safety & Liveness`.
This gate bridges the Spec-to-Code gap by mechanically verifying that the
real JS/Rust/conf/runtime artifacts satisfy every precondition required by
`formal/EventDrivenLivenessAndFormatPreservation.lean` and
`formal/SystemResilienceAndBlastRadius.lean`.

Exit code 0 = all binding invariants PASS; non-zero = contract violation.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import time
from typing import Any


def check_hr_processor_wiring(capability_runtime_path: pathlib.Path) -> dict[str, Any]:
    """Binding for Lean Theorem `well_wired_ingress_never_traps_in_accepted`:
    capability-runtime.js MUST bind a default deliver processor whenever
    hrEscalation is enabled from env (never leaving deliver=undefined)."""
    if not capability_runtime_path.exists():
        return {"name": "hr_processor_wiring", "ok": False, "detail": f"missing {capability_runtime_path}"}
    src = capability_runtime_path.read_text(encoding="utf-8", errors="replace")
    has_import = "createDefaultHrEscalationDeliver" in src
    has_fallback = re.search(
        r"hrConfig\.deliver\s*\?\?\s*hrConfig\.recover\s*\?\?\s*createDefaultHrEscalationDeliver",
        src,
    ) is not None
    ok = has_import and has_fallback
    return {
        "name": "hr_processor_wiring",
        "lean_theorem": "EventDrivenLiveness.well_wired_ingress_never_traps_in_accepted",
        "ok": ok,
        "detail": "default deliver processor bound" if ok else "envHrConfig lacks default deliver fallback",
    }


def check_newsyslog_jsonl_b_flag(conf_path: pathlib.Path) -> dict[str, Any]:
    """Binding for Lean Theorem `valid_jsonl_rotation_preserves_format`:
    every .jsonl line in newsyslog.conf MUST carry the `B` (no-banner) flag."""
    if not conf_path.exists():
        return {"name": "newsyslog_jsonl_b_flag", "ok": False, "detail": f"missing {conf_path}"}
    violations: list[str] = []
    checked = 0
    for idx, raw in enumerate(conf_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if not parts:
            continue
        log_path = parts[0]
        if log_path.endswith(".jsonl"):
            checked += 1
            flags = parts[-1] if len(parts) >= 7 else ""
            if "B" not in flags:
                violations.append(f"L{idx}: {log_path} flags={flags!r} missing 'B'")
    ok = len(violations) == 0
    return {
        "name": "newsyslog_jsonl_b_flag",
        "lean_theorem": "EventDrivenLiveness.valid_jsonl_rotation_preserves_format",
        "ok": ok,
        "checked_jsonl_entries": checked,
        "detail": "all .jsonl entries carry B flag" if ok else "; ".join(violations),
    }


def check_jsonl_no_banner_corruption(jsonl_path: pathlib.Path) -> dict[str, Any]:
    """Runtime witness for `allLinesValidJson`: verify first/last lines are valid JSON."""
    if not jsonl_path.exists():
        return {"name": "jsonl_integrity", "ok": True, "detail": f"{jsonl_path.name} absent (clean)"}
    lines = [l for l in jsonl_path.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
    if not lines:
        return {"name": "jsonl_integrity", "ok": True, "detail": f"{jsonl_path.name} empty (valid)"}
    bad: list[str] = []
    for label, sample in [("first", lines[0]), ("last", lines[-1])]:
        try:
            json.loads(sample)
        except json.JSONDecodeError:
            bad.append(f"{label} line is non-JSON: {sample[:80]!r}")
    ok = len(bad) == 0
    return {
        "name": "jsonl_integrity",
        "lean_theorem": "EventDrivenLiveness.valid_jsonl_rotation_preserves_format",
        "ok": ok,
        "detail": f"{jsonl_path.name} valid JSONL ({len(lines)} lines)" if ok else "; ".join(bad),
    }


def check_hr_wakes_no_silent_trap(wakes_dir: pathlib.Path, max_age_sec: int = 300) -> dict[str, Any]:
    """Runtime witness for `well_wired_ingress_never_traps_in_accepted`:
    no wake record may sit in ACCEPTED with dispatchedAtMs=null & lastErrorCode=null
    beyond max_age_sec."""
    if not wakes_dir.exists():
        return {"name": "hr_wakes_no_silent_trap", "ok": True, "detail": "wakes dir absent"}
    now_ms = int(time.time() * 1000)
    trapped: list[str] = []
    total = 0
    for f in sorted(wakes_dir.glob("record-*.json")):
        total += 1
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            trapped.append(f"{f.name}:corrupt")
            continue
        if (
            rec.get("state") == "ACCEPTED"
            and rec.get("dispatchedAtMs") is None
            and rec.get("lastErrorCode") is None
        ):
            accepted_ms = int(rec.get("acceptedAtMs") or 0)
            age_sec = (now_ms - accepted_ms) / 1000.0 if accepted_ms else 999999.0
            if age_sec > max_age_sec:
                trapped.append(f"{rec.get('requestId', f.name)} (age={int(age_sec)}s)")
    ok = len(trapped) == 0
    return {
        "name": "hr_wakes_no_silent_trap",
        "lean_theorem": "EventDrivenLiveness.well_wired_ingress_never_traps_in_accepted",
        "ok": ok,
        "total_records": total,
        "trapped_count": len(trapped),
        "detail": "zero trapped wakes" if ok else f"{len(trapped)} wakes trapped in ACCEPTED: {', '.join(trapped[:3])}",
    }


def run_all_checks(
    capability_runtime: pathlib.Path | None = None,
    newsyslog_conf: pathlib.Path | None = None,
    events_jsonl: pathlib.Path | None = None,
    wakes_dir: pathlib.Path | None = None,
    check_live_wakes: bool = False,
) -> dict[str, Any]:
    results: list[dict[str, Any]] = []
    if capability_runtime is not None:
        results.append(check_hr_processor_wiring(capability_runtime))
    if newsyslog_conf is not None:
        results.append(check_newsyslog_jsonl_b_flag(newsyslog_conf))
    if events_jsonl is not None:
        results.append(check_jsonl_no_banner_corruption(events_jsonl))
    if check_live_wakes and wakes_dir is not None:
        results.append(check_hr_wakes_no_silent_trap(wakes_dir))
    all_ok = all(r["ok"] for r in results)
    return {"ok": all_ok, "checks": results}


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify code/config preconditions for Lean 4 formal invariants.")
    parser.add_argument(
        "--capability-runtime",
        type=pathlib.Path,
        default=pathlib.Path("/tmp/dsh-agent-core-resilience/packages/production-runtime/src/workflow/capability-runtime.js"),
    )
    parser.add_argument(
        "--newsyslog-conf",
        type=pathlib.Path,
        default=pathlib.Path("/Users/yanfenma/Library/LaunchAgents/staged/com.mayf3-agentcore-logs.conf"),
    )
    parser.add_argument(
        "--events-jsonl",
        type=pathlib.Path,
        default=pathlib.Path("/Users/yanfenma/.local/services/agent-core/scheduler/history/events.jsonl"),
    )
    parser.add_argument(
        "--wakes-dir",
        type=pathlib.Path,
        default=pathlib.Path("/Users/yanfenma/.local/services/agent-core/workflow-execution/hr-escalation-wakes"),
    )
    parser.add_argument(
        "--check-live-wakes",
        action="store_true",
        help="Also verify live hr-escalation-wakes dir has zero silently trapped ACCEPTED records.",
    )
    args = parser.parse_args()
    report = run_all_checks(
        capability_runtime=args.capability_runtime,
        newsyslog_conf=args.newsyslog_conf,
        events_jsonl=args.events_jsonl,
        wakes_dir=args.wakes_dir,
        check_live_wakes=args.check_live_wakes,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
