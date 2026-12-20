import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "tools" / "governance"))

import hr_governance_integration as hgi


class TestHrGovernanceIntegration(unittest.TestCase):
    def test_cto_role_upgrade_packet_is_valid_and_compact(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        errors = hgi.validate_role_upgrade_packet(packet, existing_agents_md_lines=120)
        self.assertEqual(errors, [])

    def test_rejects_agents_md_line_cap_overflow(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        errors = hgi.validate_role_upgrade_packet(packet, existing_agents_md_lines=148)
        self.assertTrue(any("150" in e for e in errors))

    def test_rejects_invalid_change_type_and_short_reason(self):
        bad = {
            "workflow_definition_key": "agent-role-upgrade-v1",
            "idempotency_key": "test-idem-key-1234",
            "input": {
                "targetAgentId": "agt_cto-agent",
                "changeType": "unknown_type",
                "changeSummary": "too short",
                "reason": "short",
                "affectedFiles": ["AGENTS.md"],
                "changeDetails": "ok",
            },
        }
        errors = hgi.validate_role_upgrade_packet(bad)
        self.assertTrue(any("changeType" in e for e in errors))
        self.assertTrue(any("changeSummary" in e for e in errors))
        self.assertTrue(any("reason" in e for e in errors))

    def test_circuit_breaker_evaluator(self):
        healthy = hgi.evaluate_circuit_breaker_snapshot(
            {"breakers": [{"workflow_key": "wf-a", "state": "CLOSED"}], "stale_running_count": 0}
        )
        self.assertTrue(healthy["healthy"])
        self.assertEqual(healthy["tripped_count"], 0)

        tripped = hgi.evaluate_circuit_breaker_snapshot(
            {
                "breakers": [
                    {"workflow_key": "wf-a", "state": "CLOSED"},
                    {"workflow_key": "wf-b", "state": "OPEN"},
                ],
                "stale_running_count": 2,
            }
        )
        self.assertFalse(tripped["healthy"])
        self.assertEqual(tripped["tripped_count"], 1)
        self.assertEqual(tripped["tripped_keys"], ["wf-b"])
        self.assertEqual(tripped["stale_running_count"], 2)

    def test_lean_proof_gate_passes_on_repo(self):
        res = hgi.check_lean_proof_gate(REPO_ROOT)
        self.assertTrue(res["passed"], f"Unexpected findings: {res}")
        self.assertEqual(
            sorted(res["checked_files"]),
            ["WorkbenchFactoryAndLiveness.lean", "WorkflowSupervision.lean"],
        )

    def test_dry_run_submission(self):
        packet_path = (
            REPO_ROOT
            / "tools"
            / "governance"
            / "hr-change-requests"
            / "cto-workbench-factory-role-upgrade.json"
        )
        packet = json.loads(packet_path.read_text(encoding="utf-8"))
        out = hgi.submit_role_upgrade(packet, dry_run=True)
        self.assertEqual(out["mode"], "dry_run")
        self.assertEqual(out["payload"]["definitionKey"], "agent-role-upgrade-v1")
        self.assertEqual(out["payload"]["input"]["targetAgentId"], "agt_cto-agent")


if __name__ == "__main__":
    unittest.main()
