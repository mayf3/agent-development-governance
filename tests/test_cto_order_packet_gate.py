import json
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))

import check_cto_order_packet_gate as gate


class TestCtoOrderPacketGate(unittest.TestCase):
    def test_v2_template_enforces_absolute_repo_path_and_mode(self):
        tpl = json.loads(
            (ROOT / "tools/governance/workflow-templates/cto_workbench_build_order_v2.json").read_text(encoding="utf-8")
        )
        self.assertEqual(gate.check_template(tpl, "cto_workbench_build_order_v2.json"), [])

    def test_four_updated_packets_pass_gate(self):
        req_dir = ROOT / "tools/governance/cto-workbench-requests"
        for name in (
            "dsh-agent-core-token-budget-and-session-bound-v1-request.json",
            "token-quota-workbench-v1-request.json",
            "content-review-workbench-v1-request.json",
            "podcast-benchmark-workbench-v1-request.json",
        ):
            data = json.loads((req_dir / name).read_text(encoding="utf-8"))
            self.assertEqual(gate.check_packet(data, name), [], name)

    def test_rejects_relative_or_missing_repo_path(self):
        v = gate.check_packet({"target_repo_path": "token-quota-workbench", "repo_mode": "create_new"}, "bad.json")
        self.assertEqual([x["code"] for x in v], ["PACKET_MISSING_ABSOLUTE_REPO_PATH"])

    def test_rejects_invalid_repo_mode(self):
        v = gate.check_packet({"target_repo_path": "/Users/x/repo", "repo_mode": "guess"}, "bad2.json")
        self.assertEqual([x["code"] for x in v], ["PACKET_INVALID_REPO_MODE"])


if __name__ == "__main__":
    unittest.main()
