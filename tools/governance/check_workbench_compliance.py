#!/usr/bin/env python3
"""Automated compliance gate for CTO Workbench Factory Spec V1 (Gates 1, 2, 3, 8).

Verifies that a workbench repository:
  - Declares a valid loopback-only workbench.manifest.json with healthPath (Gates 1 & 3)
  - Inherits packages/workbench-bridge/ with verified workbench-bridge.lock.json SHA-256 (Gate 2)
  - Adopts mayf3-visual-system with verified visual-system.lock.json and non-legacy alignment (Gate 8)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_workbench(repo_dir: Path) -> dict[str, Any]:
    repo_dir = repo_dir.resolve()
    violations: list[dict[str, str]] = []
    checks: dict[str, bool] = {
        "manifest_loopback_and_health": False,
        "workbench_bridge_lock": False,
        "visual_system_lock": False,
    }

    # --- Gates 1 & 3: workbench.manifest.json ---
    manifest_path = repo_dir / "workbench.manifest.json"
    manifest: dict[str, Any] | None = None
    if not manifest_path.is_file():
        violations.append({"gate": "gate_1_3_manifest", "reason": "Missing workbench.manifest.json"})
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append({"gate": "gate_1_3_manifest", "reason": f"Invalid JSON in workbench.manifest.json: {exc}"})
        if isinstance(manifest, dict):
            missing = [k for k in ("id", "name", "port", "healthPath") if not manifest.get(k)]
            if missing:
                violations.append({"gate": "gate_1_3_manifest", "reason": f"Manifest missing required fields: {missing}"})
            portal_health = manifest.get("portalHealth") or {}
            if portal_health.get("loopbackOnly") is False:
                violations.append({"gate": "gate_1_loopback", "reason": "Manifest declares loopbackOnly=false"})
            raw_manifest = manifest_path.read_text(encoding="utf-8")
            if "0.0.0.0" in raw_manifest:
                violations.append({"gate": "gate_1_loopback", "reason": "Manifest references public bind 0.0.0.0"})
            if not any(v["gate"].startswith("gate_1") for v in violations):
                checks["manifest_loopback_and_health"] = True

    # --- Gate 2: workbench-bridge.lock.json ---
    bridge_lock_path = repo_dir / "workbench-bridge.lock.json"
    if not bridge_lock_path.is_file():
        violations.append({
            "gate": "gate_2_workbench_bridge",
            "reason": "Missing workbench-bridge.lock.json (run packages/workbench-bridge/sync_bridge.py)",
        })
    else:
        try:
            bridge_lock = json.loads(bridge_lock_path.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append({"gate": "gate_2_workbench_bridge", "reason": f"Invalid JSON in workbench-bridge.lock.json: {exc}"})
            bridge_lock = None
        if isinstance(bridge_lock, dict):
            files = bridge_lock.get("files")
            if not isinstance(files, dict) or not files:
                violations.append({"gate": "gate_2_workbench_bridge", "reason": "workbench-bridge.lock.json has empty or missing 'files' map"})
            else:
                drift = []
                for rel, expected_sha in files.items():
                    target = repo_dir / rel
                    if not target.is_file():
                        drift.append(f"missing:{rel}")
                    elif not isinstance(expected_sha, str) or _sha256(target) != expected_sha:
                        drift.append(f"sha_mismatch:{rel}")
                if drift:
                    violations.append({"gate": "gate_2_workbench_bridge", "reason": f"Bridge files out of sync: {', '.join(drift[:5])}"})
                else:
                    checks["workbench_bridge_lock"] = True

    # --- Gate 8: mayf3-visual-system + visual-system.lock.json ---
    visual_lock_path = repo_dir / "visual-system.lock.json"
    if not visual_lock_path.is_file():
        violations.append({
            "gate": "gate_8_visual_system",
            "reason": "Missing visual-system.lock.json (run mayf3-visual-system/tools/sync-consumer.py)",
        })
    else:
        try:
            visual_lock = json.loads(visual_lock_path.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append({"gate": "gate_8_visual_system", "reason": f"Invalid JSON in visual-system.lock.json: {exc}"})
            visual_lock = None
        if isinstance(visual_lock, dict):
            if visual_lock.get("repository") != "mayf3-visual-system":
                violations.append({
                    "gate": "gate_8_visual_system",
                    "reason": f"visual-system.lock.json repository must be 'mayf3-visual-system', got {visual_lock.get('repository')!r}",
                })
            sha = str(visual_lock.get("manifestSha256") or "")
            if not SHA256_RE.match(sha):
                violations.append({
                    "gate": "gate_8_visual_system",
                    "reason": "visual-system.lock.json missing valid 64-hex manifestSha256",
                })
            asset_rel = str(visual_lock.get("path") or "").strip()
            if not asset_rel or not (repo_dir / asset_rel).exists():
                violations.append({
                    "gate": "gate_8_visual_system",
                    "reason": f"Visual system asset path missing on disk: {asset_rel!r}",
                })

    if isinstance(manifest, dict):
        arch = manifest.get("architecture") or {}
        if isinstance(arch, dict):
            if str(arch.get("alignment") or "").lower() == "legacy":
                violations.append({
                    "gate": "gate_8_visual_system",
                    "reason": "workbench.manifest.json still declares architecture.alignment='legacy'",
                })
            vs = str(arch.get("visualSystem") or "")
            if vs and "mayf3-visual-system" not in vs:
                violations.append({
                    "gate": "gate_8_visual_system",
                    "reason": f"workbench.manifest.json architecture.visualSystem must reference mayf3-visual-system, got {vs!r}",
                })

    if not any(v["gate"] == "gate_8_visual_system" for v in violations):
        checks["visual_system_lock"] = True

    return {
        "repo": str(repo_dir),
        "ok": len(violations) == 0,
        "checks": checks,
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify CTO Workbench Factory compliance gates (Gates 1, 2, 3, 8).")
    parser.add_argument("repo_dir", help="Path to the workbench repository root")
    parser.add_argument("--json", action="store_true", help="Print JSON report")
    args = parser.parse_args(argv)

    result = check_workbench(Path(args.repo_dir))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["ok"] else "FAIL"
        print(f"WORKBENCH_COMPLIANCE_GATE: {status} ({result['repo']})")
        for name, passed in result["checks"].items():
            print(f"  [{'OK' if passed else 'FAIL'}] {name}")
        for v in result["violations"]:
            print(f"  - {v['gate']}: {v['reason']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
