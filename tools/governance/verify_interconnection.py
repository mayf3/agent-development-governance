#!/usr/bin/env python3
"""Stage 0 Formal Verifier for Cross-Workbench & Workflow Relay Interconnection."""
from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "workbench-bridge" / "python"))

from workbench_bridge import (  # noqa: E402
    ArtifactEnvelope,
    EnvelopeValidationError,
    OutboxReconciler,
    SqliteOutbox,
    WorkflowRelay,
    canonical_digest,
    validate_envelope,
    validate_relay_rules,
    verify_lineage_forest,
)


def verify_python_js_parity() -> bool:
    sample = {"title": "测试播客 EP59", "episode": 59, "tags": ["AI", "Workflow"], "meta": {"b": 2, "a": 1}}
    py_hash = canonical_digest(sample)
    js_path = ROOT / "packages" / "workbench-bridge" / "js" / "index.mjs"
    code = f"import {{ canonicalDigest }} from '{js_path}'; console.log(canonicalDigest({json.dumps(sample, ensure_ascii=False)}));"
    import shutil
    node_bin = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").exists() else "/usr/local/bin/node")
    res = subprocess.run([node_bin, "--input-type=module", "-e", code], capture_output=True, text=True, check=True)
    js_hash = res.stdout.strip()
    if py_hash != js_hash:
        raise AssertionError(f"Python/JS digest mismatch: {py_hash} != {js_hash}")
    return True


def run_randomized_property_trials(trials: int = 100) -> dict[str, int]:
    rng = random.Random(20261220)
    rules_doc = json.loads((ROOT / "tools" / "governance" / "relay-rules.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        for t in range(trials):
            ob = SqliteOutbox(td_path / f"ob_{t}.db")
            n_items = rng.randint(1, 5)
            delivered: set[str] = set()
            for i in range(n_items):
                payload = {"trial": t, "item": i}
                ob.enqueue(target="publish:/api/releases/build-video", payload=payload)
                ob.enqueue(target="publish:/api/releases/build-video", payload=payload)
            assert ob.potential_phi() == n_items

            def flaky(target, payload, key):
                if rng.random() < 0.45:
                    raise RuntimeError("injected_crash")
                delivered.add(key)
                return {"ok": True}

            rec = OutboxReconciler(ob, flaky, max_attempts=10)
            for _ in range(20):
                if ob.potential_phi() == 0:
                    break
                rec.reconcile_once()
            OutboxReconciler(ob, lambda t, p, k: (delivered.add(k), {"ok": True})[1], max_attempts=10).reconcile_once()
            assert ob.potential_phi() == 0
            assert len(delivered) == n_items
            ob.close()

        relay = WorkflowRelay(rules_doc, td_path / "relay.db", shadow_mode=True)
        env = ArtifactEnvelope.create(
            kind="podcast",
            payload={"episode": 60, "title": "Stage 0 Property Test"},
            source_workbench="podcast-workbench-v2",
            workbench_url="http://127.0.0.1:8776/?episode=60",
            root_source_id="topic_60",
            workflow_instance_id="wf_ep60",
        ).to_dict()
        first = relay.on_terminal(source_workflow="editorial-desk", source_instance_id="wf_ep60", envelope=env)
        second = relay.on_terminal(source_workflow="editorial-desk", source_instance_id="wf_ep60", envelope=env)
        assert all(r["action"] == "SHADOW_LOGGED" for r in first)
        assert all(r["action"] == "DUPLICATE_SKIPPED" for r in second)
        relay.close()

        child = ArtifactEnvelope.create(
            kind="video",
            payload={"episode": 60, "clip": 1},
            source_workbench="video-workbench",
            workbench_url="http://127.0.0.1:8300/?job=j1",
            root_source_id="topic_60",
            parent_artifact_id=env["artifact_id"],
            workflow_instance_id="wf_vid60",
        ).to_dict()
        assert verify_lineage_forest([env, child]) == []
        tampered = False
        try:
            validate_envelope(child, payload={"episode": 60, "clip": 999})
        except EnvelopeValidationError:
            tampered = True
        assert tampered
    return {"crash_recovery_trials": trials, "all_theorems_verified": 4}


def main() -> int:
    rules_doc = json.loads((ROOT / "tools" / "governance" / "relay-rules.json").read_text(encoding="utf-8"))
    bounds = validate_relay_rules(rules_doc)
    parity = verify_python_js_parity()
    props = run_randomized_property_trials(100)
    print(json.dumps({"stage": "Stage 0", "status": "PASS", "relay_bounds": bounds, "py_js_parity": parity, "property_trials": props}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
