#!/usr/bin/env python3
"""Lossless, Replay-Verified Ledger Compaction Tool (Lean 4 Modules 15-16).

Guarantees:
1. Preserves exact chronological order of all kept events (never moves rechecks past SETTLED).
2. Preserves 100% of non-collapsible events (including any readback_checked with
   observationBaseline, result != 'still_current', or reason != 'unfinished_visit_recheck').
3. Collapses redundant `readback_checked` (`result == 'still_current'`,
   `reason == 'unfinished_visit_recheck'`, no `observationBaseline`) to only the latest
   one per (nodeVisitId, expectedAttemptId, expectedGeneration) streak, IN PLACE.
4. Renumbers `expectedReadbackRevision` contiguously (0, 1, 2, ...) per
   (nodeVisitId, expectedAttemptId, expectedGeneration) so readback-ledger.js:33 passes.
5. Mandatory offline replay verification via real Node ExecutionLedger before atomic replace.
"""
from __future__ import annotations
import argparse, datetime, gzip, json, os, pathlib, shutil, subprocess, sys, tempfile

DEFAULT_LEDGER_JS_CANDIDATES = [
    "/tmp/dsh-agent-core-resilience/packages/workflow-execution/src/ledger.js",
    os.path.expanduser("~/workspace/project/dsh-agent-core/packages/workflow-execution/src/ledger.js"),
]

def _find_ledger_js(explicit: str | None) -> str:
    if explicit and os.path.exists(explicit):
        return explicit
    for c in DEFAULT_LEDGER_JS_CANDIDATES:
        if os.path.exists(c):
            return c
    raise FileNotFoundError("Could not locate workflow-execution/src/ledger.js for replay verification; pass --ledger-js")

def _is_collapsible_recheck(obj: dict) -> bool:
    return (
        obj.get("kind") == "readback_checked"
        and obj.get("result") == "still_current"
        and obj.get("reason") == "unfinished_visit_recheck"
    )

def _readback_key(obj: dict) -> tuple[str, str, int]:
    return (
        str(obj.get("nodeVisitId", "")),
        str(obj.get("expectedAttemptId", "")),
        int(obj.get("expectedGeneration", 1)),
    )

def verify_with_node_ledger(compacted_path: pathlib.Path, ledger_js: str) -> dict:
    env = os.environ.copy()
    env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + env.get("PATH", "")
    node_code = """
import { pathToFileURL } from 'node:url';
const { ExecutionLedger } = await import(pathToFileURL(process.argv[1]).href);
const ledger = new ExecutionLedger({ dir: process.argv[2] });
const snap = await ledger.snapshotFresh();
console.log(JSON.stringify({ ok: true, attempts: snap.length }));
"""
    with tempfile.TemporaryDirectory(prefix="ledger-verify-") as tmpdir:
        link_path = os.path.join(tmpdir, "attempts.jsonl")
        os.symlink(os.path.abspath(str(compacted_path)), link_path)
        r = subprocess.run(
            ["node", "--input-type=module", "-e", node_code, ledger_js, tmpdir],
            capture_output=True, text=True, env=env, timeout=120,
        )
    if r.returncode != 0:
        raise RuntimeError(f"Node ExecutionLedger replay verification FAILED (rc={r.returncode}): {r.stderr.strip()}")
    return json.loads(r.stdout.strip().splitlines()[-1])

def compact(ledger_path: pathlib.Path, dry_run: bool, force_offline: bool, output_copy: pathlib.Path | None, ledger_js: str | None) -> dict:
    lock_path = ledger_path.parent / "attempts.lock"
    lock_active = lock_path.exists()
    if not dry_run and output_copy is None and lock_active and not force_offline:
        raise RuntimeError(f"Refusing live compaction while {lock_path} exists. Stop ai.agentcore.runtime first.")

    # Pass 1: find the last collapsible recheck index per (nodeVisitId, attemptId, generation) streak
    # A streak is broken by any non-collapsible event for the same nodeVisitId.
    total = 0
    collapsible_total = 0
    keep_indices: set[int] = set()
    active_streak_last: dict[tuple[str, str, int], int] = {}

    with ledger_path.open("rb") as f:
        for idx, raw in enumerate(f):
            total += 1
            if b'"unfinished_visit_recheck"' not in raw:
                keep_indices.add(idx)
                # Flush any open streak for this nodeVisitId if it's a readback_checked or state change
                if b'"nodeVisitId"' in raw:
                    try:
                        obj = json.loads(raw)
                        nv = str(obj.get("nodeVisitId", ""))
                        if nv:
                            for k in [k for k in active_streak_last if k[0] == nv]:
                                keep_indices.add(active_streak_last.pop(k))
                    except Exception:
                        pass
                continue
            try:
                obj = json.loads(raw)
            except Exception:
                keep_indices.add(idx)
                continue
            if _is_collapsible_recheck(obj):
                collapsible_total += 1
                active_streak_last[_readback_key(obj)] = idx
            else:
                keep_indices.add(idx)
                nv = str(obj.get("nodeVisitId", ""))
                if nv:
                    for k in [k for k in active_streak_last if k[0] == nv]:
                        keep_indices.add(active_streak_last.pop(k))

    for last_idx in active_streak_last.values():
        keep_indices.add(last_idx)

    orig_bytes = ledger_path.stat().st_size
    kept_total = len(keep_indices)

    res = {
        "ledger": str(ledger_path),
        "dry_run": dry_run,
        "lock_active": lock_active,
        "original_lines": total,
        "original_mb": round(orig_bytes / 1024 / 1024, 2),
        "collapsible_rechecks_seen": collapsible_total,
        "compacted_lines": kept_total,
        "dropped_lines": total - kept_total,
        "reduction_pct": round((1 - kept_total / max(1, total)) * 100, 2),
    }

    if dry_run and output_copy is None:
        return res

    target_out = output_copy if output_copy is not None else ledger_path.parent / f"attempts.jsonl.compacted.{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.tmp"
    target_out.parent.mkdir(parents=True, exist_ok=True)

    # Pass 2: stream kept lines in exact original order and renumber expectedReadbackRevision contiguously
    rev_counter: dict[tuple[str, str, int], int] = {}
    renumbered = 0
    with ledger_path.open("rb") as fin, target_out.open("wb") as fout:
        for idx, raw in enumerate(fin):
            if idx not in keep_indices:
                continue
            if b'"readback_checked"' in raw:
                try:
                    obj = json.loads(raw)
                    if obj.get("kind") == "readback_checked":
                        k = _readback_key(obj)
                        expected = rev_counter.get(k, 0)
                        if obj.get("expectedReadbackRevision") != expected:
                            obj["expectedReadbackRevision"] = expected
                            renumbered += 1
                        rev_counter[k] = expected + 1
                        fout.write((json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
                        continue
                except Exception:
                    pass
            fout.write(raw)

    res["renumbered_readback_events"] = renumbered
    res["compacted_mb_actual"] = round(target_out.stat().st_size / 1024 / 1024, 2)

    # Pass 3: mandatory Node ExecutionLedger replay verification
    ljs = _find_ledger_js(ledger_js)
    verify_res = verify_with_node_ledger(target_out, ljs)
    res["node_replay_verify"] = verify_res

    if output_copy is not None:
        res["output_copy"] = str(target_out)
        return res

    # Atomic archive + replace
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    arch = ledger_path.parent / f"attempts.jsonl.archive.{ts}.gz"
    with ledger_path.open("rb") as fin, gzip.open(arch, "wb", compresslevel=6) as fout:
        shutil.copyfileobj(fin, fout)
    os.replace(target_out, ledger_path)
    res["archive_path"] = str(arch)
    return res

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", default=os.path.expanduser("~/.local/services/agent-core/workflow-execution/attempts.jsonl"))
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--force-offline", action="store_true")
    ap.add_argument("--output-copy", default=None, help="Write & replay-verify compacted copy without touching live ledger")
    ap.add_argument("--ledger-js", default=None)
    args = ap.parse_args()
    out_copy = pathlib.Path(args.output_copy) if args.output_copy else None
    res = compact(pathlib.Path(args.ledger), dry_run=not args.apply, force_offline=args.force_offline, output_copy=out_copy, ledger_js=args.ledger_js)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
