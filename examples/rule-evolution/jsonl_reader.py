#!/usr/bin/env python3
"""The JSONL admission reader that the rule-evolution example compares.

Frozen from `check_jsonl_no_banner_corruption` in this repository's
`tools/governance/check_formal_invariants_binding.py` at commit
`80c6c96fcdfebbbd249f5aad9690726cc2279182`, with the two helpers it calls. The live reader moved to
mayf3/agent-control with the platform body; the example compares this frozen
function and no longer follows that repository. The theorem named in each
result is the platform model's binding as it was then: a label here, not a
claim this file proves.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
from typing import Any

ROTATION = "EventDrivenLiveness.valid_jsonl_rotation_preserves_format"
OBSERVATIONS = {"jsonl_integrity": ("JSONL_BYTES", ROTATION)}


def _result(name: str, status: str, detail: str, **fields: Any) -> dict[str, Any]:
    kind, theorem = OBSERVATIONS[name]
    return {
        "name": name, "evidence_kind": kind, "lean_theorem": theorem,
        "behavior_verified": False, "status": status, "ok": status == "PASS",
        "detail": detail, **fields,
    }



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
