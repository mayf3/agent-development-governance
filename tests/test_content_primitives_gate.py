import tempfile
import unittest
from pathlib import Path

from tools.governance.check_content_primitives_gate import audit_primitives_dir


class TestContentPrimitivesGate(unittest.TestCase):
    def _write(self, root: Path, rel: str, content: str) -> None:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    def test_valid_library_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "observation/O-EP61.md", "---\nid: O-EP61\nobservation_kind: MEASUREMENT\nremote_url: https://www.xiaoyuzhoufm.com/episode/demo\nsupports: [C1]\ncontradicts: []\n---\n# O-EP61\n")
            self._write(root, "claim/C1.md", "---\nid: C1\nstatus: INCONCLUSIVE\nsupported_by: [O-EP61]\ncontradicted_by: []\n---\n# C1\n")
            self._write(root, "decision/D1.md", "---\nid: D1\nowner_approved: true\n---\n# D1\n")
            res = audit_primitives_dir(root)
            self.assertTrue(res["ok"], res)

    def test_catches_pii_and_asymmetric_links_and_unapproved_decision(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, "observation/O1.md", "---\nid: O1\nobservation_kind: MEASUREMENT\nsupports: [C1]\n---\n联系 13800138000\n")
            self._write(root, "claim/C1.md", "---\nid: C1\nstatus: INCONCLUSIVE\nsupported_by: []\n---\n# C1\n")
            self._write(root, "decision/D1.md", "---\nid: D1\nowner_approved: false\n---\n# D1\n")
            res = audit_primitives_dir(root)
            self.assertFalse(res["ok"])
            gates = {v["gate"] for v in res["violations"]}
            self.assertIn("privacy_pii", gates)
            self.assertIn("online_provenance", gates)
            self.assertIn("link_symmetry", gates)
            self.assertIn("human_sovereignty", gates)

    def test_catches_wip_cap_exceeded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(1, 10):
                self._write(root, f"claim/C{i}.md", f"---\nid: C{i}\nstatus: INCONCLUSIVE\nsupported_by: []\ncontradicted_by: []\n---\n# C{i}\n")
            res = audit_primitives_dir(root)
            self.assertFalse(res["ok"])
            self.assertTrue(any(v["gate"] == "wip_cap" for v in res["violations"]))


if __name__ == "__main__":
    unittest.main()
