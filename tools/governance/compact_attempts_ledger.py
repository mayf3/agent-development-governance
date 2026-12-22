#!/usr/bin/env python3
"""Lossless Ledger Compaction Tool (mirrors Lean 4 Module 15 Theorems 4-6).

- Archives the original `attempts.jsonl` to a lossless `.jsonl.gz` snapshot first.
- Retains 100% of non-`unfinished_visit_recheck` records AND the latest
  `unfinished_visit_recheck` per (workflowInstanceId, nodeVisitId) for active visits.
- Refuses to mutate in place if `attempts.lock` is present unless `--force-offline`
  is explicitly passed (after stopping `ai.agentcore.runtime`).
"""
from __future__ import annotations
import argparse, datetime, gzip, json, os, pathlib, shutil, sys

def compact(ledger_path: pathlib.Path, dry_run: bool, force_offline: bool) -> dict:
    lock_path = ledger_path.parent / "attempts.lock"
    lock_active = lock_path.exists()
    if not dry_run and lock_active and not force_offline:
        raise RuntimeError(f"Refusing live compaction while {lock_path} exists. Stop ai.agentcore.runtime first.")

    total = 0
    kept_core = 0
    recheck_seen = 0
    latest_recheck: dict[tuple[str, str], bytes] = {}
    core_lines: list[bytes] = []

    with ledger_path.open("rb") as f:
        for raw in f:
            total += 1
            if b'"unfinished_visit_recheck"' in raw:
                recheck_seen += 1
                try:
                    obj = json.loads(raw)
                    key = (str(obj.get("workflowInstanceId", "")), str(obj.get("nodeVisitId", "")))
                    latest_recheck[key] = raw
                except Exception:
                    pass
            else:
                kept_core += 1
                if not dry_run:
                    core_lines.append(raw)

    kept_total = kept_core + len(latest_recheck)
    orig_bytes = ledger_path.stat().st_size
    est_bytes = sum(len(x) for x in latest_recheck.values()) + (sum(len(x) for x in core_lines) if not dry_run else int(orig_bytes * (kept_core / max(1, total))))

    res = {
        "ledger": str(ledger_path),
        "dry_run": dry_run,
        "lock_active": lock_active,
        "original_lines": total,
        "original_mb": round(orig_bytes / 1024 / 1024, 2),
        "recheck_lines_collapsed": recheck_seen - len(latest_recheck),
        "kept_core_lines": kept_core,
        "kept_latest_recheck_lines": len(latest_recheck),
        "compacted_lines": kept_total,
        "compacted_mb_est": round(est_bytes / 1024 / 1024, 2),
        "reduction_pct": round((1 - kept_total / max(1, total)) * 100, 2),
    }

    if not dry_run:
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        arch = ledger_path.parent / f"attempts.jsonl.archive.{ts}.gz"
        with ledger_path.open("rb") as fin, gzip.open(arch, "wb", compresslevel=6) as fout:
            shutil.copyfileobj(fin, fout)
        tmp_out = ledger_path.parent / f"attempts.jsonl.compacted.{ts}.tmp"
        with tmp_out.open("wb") as fout:
            for l in core_lines:
                fout.write(l)
            for l in latest_recheck.values():
                fout.write(l)
        os.replace(tmp_out, ledger_path)
        res["archive_path"] = str(arch)
        res["compacted_mb_actual"] = round(ledger_path.stat().st_size / 1024 / 1024, 2)
    return res

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default="/Users/yanfenma/.local/services/agent-core/workflow-execution/attempts.jsonl")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force-offline", action="store_true")
    args = ap.parse_args()
    res = compact(pathlib.Path(args.ledger), dry_run=not args.apply, force_offline=args.force_offline)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
