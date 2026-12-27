#!/usr/bin/env python3
"""Check selected observations related to EventDrivenLiveness (Module 18).

An ok result or exit 0 covers only the named observations. A source hint
cannot establish IngressWellWired. JSONL success covers the nonempty bytes
read, not rotation behavior, future appends, or the active configuration.
FAIL records contrary evidence. UNKNOWN records insufficient coverage.
Neither passes. No code in a supplied artifact is executed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
import time
from typing import Any


WIRING = "EventDrivenLiveness.well_wired_ingress_never_traps_in_accepted"
ROTATION = "EventDrivenLiveness.valid_jsonl_rotation_preserves_format"
OBSERVATIONS = {
    "hr_processor_wiring": ("SOURCE_HINT", WIRING),
    "newsyslog_jsonl_b_flag": ("CONFIG_OBSERVATION", ROTATION),
    "jsonl_integrity": ("JSONL_BYTES", ROTATION),
    "hr_wakes_no_silent_trap": ("WAKE_RECORDS", WIRING),
}


def _result(name: str, status: str, detail: str, **fields: Any) -> dict[str, Any]:
    kind, theorem = OBSERVATIONS[name]
    return {
        "name": name, "evidence_kind": kind, "lean_theorem": theorem,
        "behavior_verified": False, "status": status, "ok": status == "PASS",
        "detail": detail, **fields,
    }


# Mask comments and ordinary literals before looking for the two source
# hints. This is a conservative lexical check, not a JavaScript parser.
_JS_MASK = re.compile(
    r"//[^\r\n\u2028\u2029]*|/\*.*?(?:\*/|\Z)"
    r"""|(['"`])(?:\\.|(?!\1)[^\\])*(?:\1|\Z)""",
    re.DOTALL,
)


def _mask_js(match: re.Match) -> str:
    token = match.group()
    if token in ("'./hr-escalation-deliver.js'", '"./hr-escalation-deliver.js"'):
        return token
    return " " if token.startswith("/") else "<literal>"


def check_hr_processor_wiring(capability_runtime_path: pathlib.Path) -> dict[str, Any]:
    """Look for import and fallback call sites without inferring reachability."""
    name = "hr_processor_wiring"
    try:
        src = _JS_MASK.sub(_mask_js, capability_runtime_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return _result(name, "UNKNOWN", "source missing, unreadable or not UTF-8")
    imported = re.search(
        r"""\bimport\s*\{\s*createDefaultHrEscalationDeliver\s*,?\s*\}\s*from\s*['"]\./hr-escalation-deliver\.js['"]""",
        src,
    )
    fallback = re.search(
        r"\bhrConfig\.deliver\s*\?\?\s*hrConfig\.recover\s*\?\?\s*createDefaultHrEscalationDeliver\s*\(",
        src,
    )
    if not (imported and fallback):
        return _result(name, "UNKNOWN", "expected import and fallback call pattern not established")
    return _result(name, "PASS", "source patterns observed, runtime wiring unverified")


def check_newsyslog_jsonl_b_flag(conf_path: pathlib.Path) -> dict[str, Any]:
    """Check the flags column of explicit .jsonl entries, not daemon state."""
    name = "newsyslog_jsonl_b_flag"
    checked = 0
    try:
        lines = conf_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return _result(name, "UNKNOWN", "configuration unavailable", checked_jsonl_entries=0)
    for idx, raw in enumerate(lines, 1):
        parts = raw.partition("#")[0].split()
        if not parts or not parts[0].endswith(".jsonl"):
            continue
        checked += 1
        # log [owner:group] mode count size when flags [pid-file [signal]]
        col = 6 if len(parts) > 1 and ":" in parts[1] else 5
        if len(parts) <= col or not re.fullmatch(r"[A-Za-z]*B[A-Za-z]*", parts[col]):
            return _result(name, "FAIL", f"L{idx}: missing B in flags column",
                           checked_jsonl_entries=checked)
    if not checked:
        return _result(name, "UNKNOWN", "no .jsonl entries observed", checked_jsonl_entries=0)
    return _result(name, "PASS", "B in all observed .jsonl flags columns",
                   checked_jsonl_entries=checked)


def _reject_constant(value: str) -> None:
    raise ValueError("invalid JSON numeric constant")


def check_jsonl_no_banner_corruption(jsonl_path: pathlib.Path) -> dict[str, Any]:
    """Check every LF-delimited UTF-8 JSON value, including interior lines.

    The digest covers raw bytes (including CRLF and any final LF). Do not
    expose record contents in errors. Stop at the first failed obligation.
    """
    name = "jsonl_integrity"
    digest = hashlib.sha256()
    checked = bytes_read = 0
    try:
        if not jsonl_path.is_file():
            return _result(name, "UNKNOWN", "missing or non-regular input", checked_lines=0)
        with jsonl_path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            for raw in stream:
                bytes_read += len(raw)
                if bytes_read > before.st_size:
                    break
                digest.update(raw)
                try:
                    json.loads(raw.decode("utf-8"), parse_constant=_reject_constant,
                               parse_int=str, parse_float=str)
                except ValueError:
                    return _result(name, "FAIL", f"L{checked+1}: invalid UTF-8 JSON value",
                                   checked_lines=checked, failed_line=checked + 1)
                checked += 1
            after = jsonl_path.stat()
            if (not os.path.samestat(before, after) or bytes_read != before.st_size
                    or before.st_mtime_ns != after.st_mtime_ns or before.st_size != after.st_size):
                return _result(name, "UNKNOWN", "file changed during scan, retry on stable input",
                               checked_lines=checked)
    except (OSError, RecursionError):
        return _result(name, "UNKNOWN", "could not read or parse the entire file", checked_lines=checked)
    if not checked:
        return _result(name, "UNKNOWN", "empty input, no observations", checked_lines=0)
    return _result(name, "PASS", "all observed lines are UTF-8 JSON values",
                   checked_lines=checked, sha256=digest.hexdigest())


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("ambiguous wake record")
    return record


def check_hr_wakes_no_silent_trap(wakes_dir: pathlib.Path, max_age_sec: int = 300) -> dict[str, Any]:
    """Inspect wake state and times at scan time. This is not a liveness test."""
    name = "hr_wakes_no_silent_trap"
    if type(max_age_sec) is not int or max_age_sec < 0:
        return _result(name, "UNKNOWN", "invalid maximum age")
    now_ms = int(time.time() * 1000)
    total = trapped = invalid = 0
    try:
        for path in wakes_dir.iterdir():
            if not path.match("record-*.json"):
                continue
            total += 1
            try:
                rec = json.loads(path.read_text(encoding="utf-8"), parse_constant=_reject_constant,
                                 object_pairs_hook=_unique_fields)
                state = rec["state"]
                accepted = rec["acceptedAtMs"]
                dispatched = rec["dispatchedAtMs"]
                if type(accepted) is not int or not 0 <= accepted <= now_ms:
                    invalid += 1
                elif state == "ACCEPTED" and dispatched is None:
                    if now_ms - accepted > max_age_sec * 1000 or rec["lastErrorCode"] is not None:
                        trapped += 1
                elif (state != "DISPATCHED" or type(dispatched) is not int
                      or not accepted <= dispatched <= now_ms):
                    invalid += 1
            except (ValueError, KeyError, TypeError, RecursionError):
                invalid += 1
    except OSError:
        return _result(name, "UNKNOWN", "wake directory or record unavailable", total_records=total)
    counts = dict(total_records=total, trapped_count=trapped, invalid_count=invalid)
    if not total:
        return _result(name, "UNKNOWN", "no wake records observed", **counts)
    if trapped or invalid:
        return _result(name, "FAIL", f"{trapped} stale or errored, {invalid} invalid", **counts)
    return _result(name, "PASS", "no stale or errored ACCEPTED wakes observed", **counts)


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
    if check_live_wakes:
        results.append(check_hr_wakes_no_silent_trap(wakes_dir) if wakes_dir is not None else
                       _result("hr_wakes_no_silent_trap", "UNKNOWN", "no wake directory supplied"))
    statuses = {r["status"] for r in results}
    status = "PASS" if statuses == {"PASS"} else "UNKNOWN"
    if "FAIL" in statuses:
        status = "FAIL"
    return {"ok": status == "PASS", "status": status, "checks": results,
            "scope": "SELECTED_OBSERVATIONS", "behavior_verified": False}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Check selected observations. Exit 0 does not certify runtime behavior or all theorem premises."
    )
    parser.add_argument(
        "--capability-runtime",
        type=pathlib.Path,
        default=pathlib.Path("/tmp/dsh-agent-core-resilience/packages/production-runtime/src/workflow/capability-runtime.js"),
    )
    parser.add_argument(
        "--newsyslog-conf",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/LaunchAgents/staged/com.mayf3-agentcore-logs.conf",
    )
    parser.add_argument(
        "--events-jsonl",
        type=pathlib.Path,
        default=pathlib.Path.home() / ".local/services/agent-core/scheduler/history/events.jsonl",
    )
    parser.add_argument(
        "--wakes-dir",
        type=pathlib.Path,
        default=pathlib.Path.home() / ".local/services/agent-core/workflow-execution/hr-escalation-wakes",
    )
    parser.add_argument(
        "--check-live-wakes",
        action="store_true",
        help="Also check for stale or errored ACCEPTED records in a non-empty wake directory.",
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
