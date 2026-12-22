#!/usr/bin/env python3
"""Static delivery-accountability gate (paired with Lean 4 Module 16).

Checks workflow templates for two proven production failure modes:
1. Targeting read-only `/api/human-cockpit/inbox` as a write destination for owner cards.
2. Requiring 14-day external feedback without honest zero-feedback / insufficient-exposure closure exits.
"""
import glob, json, os, sys

HONEST_CLOSURE_MARKERS = (
    "closedzerofeedbackhonest",
    "zero_feedback",
    "zero-feedback",
    "零反馈",
    "closedinsufficientexposure",
    "insufficient_exposure",
    "曝光不足",
)

def audit_templates(template_dir: str) -> list[str]:
    violations = []
    for path in sorted(glob.glob(os.path.join(template_dir, "*.json"))):
        name = os.path.basename(path)
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        low = raw.lower()
        # Gate 1: readonly_inbox_rejected_statically
        if "/api/human-cockpit/inbox" in low:
            violations.append(
                f"{name}: references read-only GET endpoint /api/human-cockpit/inbox (Module 16: readonly_inbox_rejected_statically)"
            )
        # Gate 2: zero_feedback_terminates_honestly
        if ("14" in low and ("feedback" in low or "反馈" in raw)) and not any(m in low for m in HONEST_CLOSURE_MARKERS):
            violations.append(
                f"{name}: 14-day feedback node lacks honest zero-feedback/insufficient-exposure closure exit (Module 16: zero_feedback_terminates_honestly)"
            )
    return violations

def main() -> int:
    tdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(__file__), "workflow-templates"
    )
    violations = audit_templates(tdir)
    if violations:
        print(f"DELIVERY_ACCOUNTABILITY_GATE: FAIL ({len(violations)} violation(s))")
        for v in violations:
            print("  -", v)
        return 1
    print("DELIVERY_ACCOUNTABILITY_GATE: PASS (0 violations)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
