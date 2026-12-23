#!/usr/bin/env python3
"""Gate enforcing explicit absolute target_repo_path & repo_mode on CTO build orders."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

VALID_REPO_MODES = {"existing", "create_new", "init_existing"}


def check_template(data: dict[str, Any], name: str = "template") -> list[dict[str, str]]:
    violations: list[dict[str, str]] = []
    cs = data.get("context_schema") or {}
    required = set(cs.get("required") or [])
    props = cs.get("properties") or {}

    for field in ("target_repo_path", "repo_mode"):
        if field not in required or field not in props:
            violations.append({
                "file": name,
                "code": "TEMPLATE_MISSING_REPO_CONTRACT",
                "detail": f"context_schema must require and define '{field}' so fresh sessions know where to build",
            })

    trp = props.get("target_repo_path") or {}
    if trp and trp.get("pattern") != "^/":
        violations.append({
            "file": name,
            "code": "TEMPLATE_REPO_PATH_NOT_ABSOLUTE",
            "detail": "context_schema.properties.target_repo_path must enforce pattern '^/'",
        })

    rm = props.get("repo_mode") or {}
    if rm and not VALID_REPO_MODES.issubset(set(rm.get("enum") or [])):
        violations.append({
            "file": name,
            "code": "TEMPLATE_REPO_MODE_INVALID",
            "detail": f"context_schema.properties.repo_mode.enum must include {sorted(VALID_REPO_MODES)}",
        })
    return violations


def check_packet(data: dict[str, Any], name: str = "packet") -> list[dict[str, str]]:
    violations: list[dict[str, str]] = []
    trp = str(data.get("target_repo_path") or "").strip()
    if not trp or not trp.startswith("/"):
        violations.append({
            "file": name,
            "code": "PACKET_MISSING_ABSOLUTE_REPO_PATH",
            "detail": f"target_repo_path must be an absolute path starting with '/', got {trp!r}",
        })
    rm = str(data.get("repo_mode") or "").strip()
    if rm not in VALID_REPO_MODES:
        violations.append({
            "file": name,
            "code": "PACKET_INVALID_REPO_MODE",
            "detail": f"repo_mode must be one of {sorted(VALID_REPO_MODES)}, got {rm!r}",
        })
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate CTO build-order template & request packets for repo-path contract.")
    parser.add_argument("--template", type=Path, help="Path to workflow template JSON")
    parser.add_argument("packets", nargs="*", type=Path, help="CTO request packet JSON files")
    args = parser.parse_args(argv)

    violations: list[dict[str, str]] = []
    if args.template:
        violations.extend(check_template(json.loads(args.template.read_text(encoding="utf-8")), args.template.name))
    for p in args.packets:
        violations.extend(check_packet(json.loads(p.read_text(encoding="utf-8")), p.name))

    status = "PASS" if not violations else "FAIL"
    print(f"CTO_ORDER_PACKET_GATE: {status} (violations={len(violations)})")
    for v in violations:
        print(f"  [{v['code']}] {v['file']} — {v['detail']}")
    return 0 if not violations else 1


if __name__ == "__main__":
    raise SystemExit(main())
