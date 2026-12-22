#!/usr/bin/env python3
"""Cross-Layer Contract Totality Checker (Code <-> Lean 4 Module 15)."""
from __future__ import annotations
import argparse, json, pathlib, re, sys

def check_responsibility_kernel(js_path: pathlib.Path) -> dict:
    txt = js_path.read_text(encoding="utf-8")
    m = re.search(r"export function toResponsibilityRegistration\b[\s\S]*?\n\}", txt)
    if not m:
        return {"ok": False, "file": str(js_path), "errors": ["toResponsibilityRegistration function not found"]}
    body = m.group(0)
    errors = []
    legacy_action_only = "decision?.action !== 'open_durable_reconciliation_no_redispatch'" in body
    allows_trusted = "trusted_not_executed_terminal" in body
    if legacy_action_only and not allows_trusted:
        errors.append("CONTRACT_VIOLATION_E_OUT_NOT_IN_E_IN: guard rejects Module 14 trusted_not_executed_terminal")
    legacy_evid_only = "decision?.evidence !== 'effect_unknown'" in body
    if legacy_evid_only and "trusted_not_executed" not in body:
        errors.append("CONTRACT_VIOLATION_EVIDENCE: guard rejects trusted_not_executed evidence")
    return {
        "ok": len(errors) == 0,
        "file": str(js_path),
        "allows_durable_reconciliation": "open_durable_reconciliation_no_redispatch" in body,
        "allows_exhausted_trusted": allows_trusted,
        "errors": errors,
    }

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", required=True, help="Path to responsibility-kernel.js")
    args = ap.parse_args()
    res = check_responsibility_kernel(pathlib.Path(args.kernel))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1

if __name__ == "__main__":
    sys.exit(main())
