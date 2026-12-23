import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from tools.governance.check_workbench_compliance import check_workbench


def _make_compliant_repo(root: Path) -> None:
    (root / "workbench.manifest.json").write_text(
        json.dumps(
            {
                "id": "demo-wb",
                "name": "Demo Workbench",
                "port": 8799,
                "healthPath": "/api/health",
                "portalHealth": {"loopbackOnly": True},
                "architecture": {
                    "skeleton": "packages/workbench-bridge",
                    "visualSystem": "mayf3-visual-system",
                    "alignment": "aligned",
                },
            }
        ),
        encoding="utf-8",
    )
    bridge_file = root / "js/index.mjs"
    bridge_file.parent.mkdir(parents=True, exist_ok=True)
    bridge_file.write_text("export const ok = true;\n", encoding="utf-8")
    sha = hashlib.sha256(bridge_file.read_bytes()).hexdigest()
    (root / "workbench-bridge.lock.json").write_text(
        json.dumps({"files": {"js/index.mjs": sha}}),
        encoding="utf-8",
    )
    visual_dir = root / "static/visual"
    visual_dir.mkdir(parents=True, exist_ok=True)
    (visual_dir / "theme.css").write_text("body.mf-theme-seaside {}\n", encoding="utf-8")
    (root / "visual-system.lock.json").write_text(
        json.dumps(
            {
                "repository": "mayf3-visual-system",
                "version": "0.1.0",
                "path": "static/visual",
                "manifestSha256": "7e6874d9f50c9cec036527b00b615e0494d9d3ae51dfc0e4b72e9d7eb205adde",
            }
        ),
        encoding="utf-8",
    )


class TestWorkbenchCompliance(unittest.TestCase):
    def test_compliant_workbench_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            res = check_workbench(root)
            self.assertTrue(res["ok"], res)
            self.assertEqual(res["violations"], [])

    def test_missing_bridge_lock_fails_gate_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "workbench-bridge.lock.json").unlink()
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["workbench_bridge_lock"])

    def test_drifted_bridge_file_fails_gate_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "js/index.mjs").write_text("export const ok = false;\n", encoding="utf-8")
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["workbench_bridge_lock"])

    def test_missing_visual_lock_fails_gate_8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "visual-system.lock.json").unlink()
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["visual_system_lock"])

    def test_legacy_alignment_in_manifest_fails_gate_8(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            m = json.loads((root / "workbench.manifest.json").read_text(encoding="utf-8"))
            m["architecture"]["alignment"] = "legacy"
            (root / "workbench.manifest.json").write_text(json.dumps(m), encoding="utf-8")
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["visual_system_lock"])


    def test_fake_css_rename_fails_gate_8_rendered_ui(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "src").mkdir(exist_ok=True)
            (root / "src/web-server.mjs").write_text(
                'const CSS = `body.mf-theme-seaside { --mf-paper:#f3f1e8; }`;\n'
                'const HTML = `<body class="mf-theme-seaside"></body>`;\n',
                encoding="utf-8",
            )
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["visual_system_rendered_ui"])
            reasons = " ".join(v["reason"] for v in res["violations"])
            self.assertIn("#f3f1e8", reasons)
            self.assertIn("seaside.css", reasons)

    def test_background_shorthand_wiping_hero_fails_gate_8_rendered_ui(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "static/visual/seaside-hero.jpg").write_bytes(b"fakejpg")
            (root / "src").mkdir(exist_ok=True)
            (root / "src/web-server.mjs").write_text(
                'const CSS = `body.mf-theme-seaside { background: var(--mf-paper-raised); }`;\n'
                'const HTML = `<link rel="stylesheet" href="/vendor/seaside.css"><body class="mf-theme-seaside"></body>`;\n',
                encoding="utf-8",
            )
            res = check_workbench(root)
            self.assertFalse(res["ok"])
            self.assertFalse(res["checks"]["visual_system_rendered_ui"])
            reasons = " ".join(v["reason"] for v in res["violations"])
            self.assertIn("background:", reasons)
            self.assertIn("seaside-hero.jpg", reasons)

    def test_real_seaside_serving_passes_gate_8_rendered_ui(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_compliant_repo(root)
            (root / "static/visual/seaside-hero.jpg").write_bytes(b"fakejpg")
            (root / "src").mkdir(exist_ok=True)
            (root / "src/web-server.mjs").write_text(
                'const ASSETS = ["/vendor/seaside.css", "/vendor/seaside-hero.jpg"];\n'
                'const HTML = `<link rel="stylesheet" href="/vendor/seaside.css"><body class="mf-theme-seaside"></body>`;\n',
                encoding="utf-8",
            )
            res = check_workbench(root)
            self.assertTrue(res["ok"], res)
            self.assertTrue(res["checks"]["visual_system_rendered_ui"])

if __name__ == "__main__":
    unittest.main()
