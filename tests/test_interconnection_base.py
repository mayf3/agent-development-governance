import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "workbench-bridge" / "python"))

from workbench_bridge import (  # noqa: E402
    ArtifactEnvelope,
    EnvelopeValidationError,
    RelayValidationError,
    WorkbenchBridge,
    validate_envelope,
    validate_relay_rules,
    verify_lineage_forest,
)


class TestInterconnectionBase(unittest.TestCase):
    def test_envelope_and_lineage_forest(self):
        root_env = ArtifactEnvelope.create(
            kind="article",
            payload={"title": "A", "body": "hello"},
            source_workbench="article-review-platform",
            workbench_url="http://127.0.0.1:17231/?article=1",
            root_source_id="thought_20261220",
            workflow_instance_id="wf_1",
        ).to_dict()
        child_env = ArtifactEnvelope.create(
            kind="release",
            payload={"release_id": "rel_1"},
            source_workbench="publish-cdw",
            workbench_url="http://127.0.0.1:18770/?release=rel_1",
            root_source_id="thought_20261220",
            parent_artifact_id=root_env["artifact_id"],
            workflow_instance_id="wf_2",
        ).to_dict()
        self.assertEqual(verify_lineage_forest([root_env, child_env]), [])

        bad = dict(root_env, workbench_url="invalid-url")
        with self.assertRaises(EnvelopeValidationError):
            validate_envelope(bad)

        orphan = dict(child_env, lineage={**child_env["lineage"], "parent_artifact_id": "missing_parent"})
        self.assertTrue(verify_lineage_forest([orphan]))

    def test_relay_rejects_cycles_and_excess_depth(self):
        cyclic = {
            "max_forward_depth": 3,
            "rules": [
                {"id": "r1", "edge_type": "forward", "source_workflow": "a", "target_workflow": "b"},
                {"id": "r2", "edge_type": "forward", "source_workflow": "b", "target_workflow": "a"},
            ],
        }
        with self.assertRaises(RelayValidationError):
            validate_relay_rules(cyclic)

        deep = {
            "max_forward_depth": 3,
            "rules": [
                {"id": "r1", "edge_type": "forward", "source_workflow": "a", "target_workflow": "b"},
                {"id": "r2", "edge_type": "forward", "source_workflow": "b", "target_workflow": "c"},
                {"id": "r3", "edge_type": "forward", "source_workflow": "c", "target_workflow": "d"},
                {"id": "r4", "edge_type": "forward", "source_workflow": "d", "target_workflow": "e"},
            ],
        }
        with self.assertRaises(RelayValidationError):
            validate_relay_rules(deep)

    def test_workbench_bridge_outbox_and_token_injection(self):
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            tok_file = td_p / "api-token"
            tok_file.write_text("local_test_tok_xyz", encoding="utf-8")
            calls = []

            def fake_post(url, body, headers):
                calls.append((url, body, headers))
                return {"ok": True, "release_id": "vid_001"}

            bridge = WorkbenchBridge(
                workbench_id="video-workbench",
                workbench_base_url="http://127.0.0.1:8300",
                outbox_db_path=td_p / "bridge.db",
                publish_token_path=tok_file,
                http_post_fn=fake_post,
            )
            env = bridge.emit_envelope(
                kind="video",
                payload={"job_id": "j1", "file": "clip.mp4"},
                deep_link_path="/?job=j1",
                root_source_id="ep59",
                workflow_instance_id="wf_vid1",
            )
            _, created1 = bridge.enqueue_publish(
                envelope=env,
                endpoint="/api/releases/build-video",
                request_body={"title": "Clip 1", "video_path": "/tmp/clip.mp4"},
            )
            _, created2 = bridge.enqueue_publish(
                envelope=env,
                endpoint="/api/releases/build-video",
                request_body={"title": "Clip 1", "video_path": "/tmp/clip.mp4"},
            )
            self.assertTrue(created1)
            self.assertFalse(created2)
            self.assertEqual(bridge.health_projection()["phi_pending"], 1)

            res = bridge.reconcile_once()
            self.assertEqual(res["phi_after"], 0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][2]["Authorization"], "Bearer local_test_tok_xyz")
            bridge.close()

    def test_sync_bridge_and_stage0_cli(self):
        with tempfile.TemporaryDirectory() as td:
            sync_script = ROOT / "packages" / "workbench-bridge" / "sync_bridge.py"
            subprocess.run([sys.executable, str(sync_script), "--target", td, "--lang", "both"], check=True)
            subprocess.run([sys.executable, str(sync_script), "--target", td, "--lang", "both", "--check"], check=True)

        verifier = ROOT / "tools" / "governance" / "verify_interconnection.py"
        out = subprocess.run([sys.executable, str(verifier)], capture_output=True, text=True, check=True)
        parsed = json.loads(out.stdout)
        self.assertEqual(parsed["status"], "PASS")
        self.assertTrue(parsed["py_js_parity"])


if __name__ == "__main__":
    unittest.main()
