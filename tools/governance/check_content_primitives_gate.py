#!/usr/bin/env python3
"""Mechanical gate enforcing Module 20 (ContentPrimitivesAndFeedbackClosure.lean).

Checks a content-primitives repository for:
  1. Bidirectional link symmetry (supports <-> supported_by, contradicts <-> contradicted_by)
  2. WIP cap: INCONCLUSIVE claims <= 8
  3. Zero PII leakage (phone numbers, WeChat IDs, QQ/group numbers, email addresses)
  4. Online provenance: incremental MEASUREMENT observations must carry remote_url or origin=BACKFILL_ARCHIVE
  5. Human sovereignty: Decision files must carry owner_approved: true
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

MAX_INCONCLUSIVE = 8
PII_PATTERNS = [
    ("phone_cn", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("wechat_id", re.compile(r"(?:微信号|wxid_)[A-Za-z0-9_-]{4,}", re.I)),
    ("group_id", re.compile(r"(?:群号|QQ群)[:：]?\s*\d{6,12}")),
]


def _parse_frontmatter(text: str) -> dict[str, Any]:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end == -1:
        return {}
    block = text[4:end]
    out: dict[str, Any] = {}
    for line in block.splitlines():
        if ":" not in line or line.lstrip().startswith("#"):
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            inner = v[1:-1].strip()
            out[k] = [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()] if inner else []
        elif v.lower() in ("true", "false"):
            out[k] = v.lower() == "true"
        else:
            out[k] = v.strip('"').strip("'")
    return out


def audit_primitives_dir(root: Path) -> dict[str, Any]:
    root = root.resolve()
    violations: list[dict[str, str]] = []
    obs_map: dict[str, dict[str, Any]] = {}
    claim_map: dict[str, dict[str, Any]] = {}
    inconclusive_count = 0

    for sub in ("goal", "state", "observation", "claim", "decision", "activity"):
        sub_dir = root / sub
        if not sub_dir.is_dir():
            continue
        for md in sorted(sub_dir.glob("*.md")):
            txt = md.read_text(encoding="utf-8")
            fm = _parse_frontmatter(txt)
            rel = str(md.relative_to(root))

            # PII scan
            for pname, pat in PII_PATTERNS:
                if pat.search(txt):
                    violations.append({"gate": "privacy_pii", "file": rel, "reason": f"Matched PII pattern: {pname}"})

            if sub == "observation":
                oid = str(fm.get("id") or md.stem)
                obs_map[oid] = fm
                kind = str(fm.get("observation_kind") or "")
                if kind == "MEASUREMENT":
                    has_url = bool(str(fm.get("remote_url") or "").strip())
                    is_backfill = str(fm.get("origin") or "").upper() == "BACKFILL_ARCHIVE"
                    if not (has_url or is_backfill):
                        violations.append({
                            "gate": "online_provenance",
                            "file": rel,
                            "reason": "MEASUREMENT observation requires remote_url or origin: BACKFILL_ARCHIVE",
                        })
            elif sub == "claim":
                cid = str(fm.get("id") or md.stem)
                claim_map[cid] = fm
                if str(fm.get("status") or "").upper() == "INCONCLUSIVE":
                    inconclusive_count += 1
            elif sub == "decision":
                if fm.get("owner_approved") is not True:
                    violations.append({
                        "gate": "human_sovereignty",
                        "file": rel,
                        "reason": "Decision requires explicit owner_approved: true",
                    })

    if inconclusive_count > MAX_INCONCLUSIVE:
        violations.append({
            "gate": "wip_cap",
            "file": "claim/",
            "reason": f"INCONCLUSIVE claims ({inconclusive_count}) exceeds cap {MAX_INCONCLUSIVE}",
        })

    # Bidirectional link symmetry: O.supports <-> C.supported_by & O.contradicts <-> C.contradicted_by
    for oid, fm in obs_map.items():
        for cid in fm.get("supports") or []:
            c = claim_map.get(cid)
            if not c or oid not in (c.get("supported_by") or []):
                violations.append({"gate": "link_symmetry", "file": oid, "reason": f"{oid}.supports -> {cid} missing reverse supported_by"})
        for cid in fm.get("contradicts") or []:
            c = claim_map.get(cid)
            if not c or oid not in (c.get("contradicted_by") or []):
                violations.append({"gate": "link_symmetry", "file": oid, "reason": f"{oid}.contradicts -> {cid} missing reverse contradicted_by"})

    for cid, fm in claim_map.items():
        for oid in fm.get("supported_by") or []:
            o = obs_map.get(oid)
            if not o or cid not in (o.get("supports") or []):
                violations.append({"gate": "link_symmetry", "file": cid, "reason": f"{cid}.supported_by -> {oid} missing reverse supports"})
        for oid in fm.get("contradicted_by") or []:
            o = obs_map.get(oid)
            if not o or cid not in (o.get("contradicts") or []):
                violations.append({"gate": "link_symmetry", "file": cid, "reason": f"{cid}.contradicted_by -> {oid} missing reverse contradicts"})

    return {
        "root": str(root),
        "ok": len(violations) == 0,
        "inconclusive_claims": inconclusive_count,
        "observations": len(obs_map),
        "claims": len(claim_map),
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit content-primitives library against Module 20 invariants.")
    parser.add_argument("root_dir", help="Path to content-primitives directory")
    parser.add_argument("--json", action="store_true", help="Output JSON")
    args = parser.parse_args(argv)
    res = audit_primitives_dir(Path(args.root_dir))
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"CONTENT_PRIMITIVES_GATE: {'PASS' if res['ok'] else 'FAIL'} (O={res['observations']}, C={res['claims']}, inconclusive={res['inconclusive_claims']})")
        for v in res["violations"]:
            print(f"  - [{v['gate']}] {v['file']}: {v['reason']}")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
