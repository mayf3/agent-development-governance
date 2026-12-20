#!/usr/bin/env python3
"""Sync pinned workbench-bridge base SDK into any consumer workbench with SHA-256 lockfile."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

BRIDGE_ROOT = Path(__file__).resolve().parent


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def collect_files(lang: str) -> list[tuple[Path, str]]:
    out: list[tuple[Path, str]] = []
    roots = []
    if lang in ("python", "both"):
        roots.append(BRIDGE_ROOT / "python" / "workbench_bridge")
    if lang in ("js", "both"):
        roots.append(BRIDGE_ROOT / "js")
    for r in roots:
        for f in sorted(r.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and not f.name.endswith(".pyc"):
                out.append((f, str(f.relative_to(BRIDGE_ROOT))))
    return out


def sync_consumer(target_dir: Path, lang: str, *, check_only: bool = False) -> int:
    files = collect_files(lang)
    lock_path = target_dir / "workbench-bridge.lock.json"
    if check_only:
        if not lock_path.is_file():
            print(f"LOCK_MISSING: {lock_path}")
            return 1
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        for src, rel in files:
            dst = target_dir / rel
            if not dst.is_file() or _sha256(dst) != _sha256(src) or lock.get("files", {}).get(rel) != _sha256(src):
                print(f"DRIFT_DETECTED: {rel}")
                return 1
        print(f"BRIDGE_SYNC_OK: {len(files)} files verified")
        return 0

    manifest: dict[str, str] = {}
    for src, rel in files:
        dst = target_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        manifest[rel] = _sha256(dst)
    lock_path.write_text(
        json.dumps({"version": "1.0.0", "lang": lang, "files": manifest}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"SYNCED {len(files)} files -> {target_dir}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", required=True, help="Target vendor directory inside consumer workbench")
    ap.add_argument("--lang", choices=("python", "js", "both"), default="both")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    return sync_consumer(Path(args.target), args.lang, check_only=args.check)


if __name__ == "__main__":
    raise SystemExit(main())
