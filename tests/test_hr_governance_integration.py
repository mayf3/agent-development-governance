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
        self.assertTrue(packet.get("domainId"))
        self.assertTrue(packet.get("definitionVersionId"))
        self.assertTrue(packet["input"].get("targetPrincipalId"))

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

    def test_dry_run_submission_matches_frozen_contract(self):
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
        payload = out["payload"]
        self.assertEqual(
            set(payload.keys()),
            {"domainId", "definitionVersionId", "externalReference", "metadata", "contextPayload"},
        )
        self.assertEqual(payload["domainId"], packet["domainId"])
        self.assertEqual(payload["definitionVersionId"], packet["definitionVersionId"])
        self.assertEqual(payload["externalReference"], packet["idempotency_key"])
        self.assertEqual(payload["contextPayload"]["targetAgentId"], "agt_cto-agent")
        self.assertEqual(
            payload["contextPayload"]["targetPrincipalId"],
            packet["input"]["targetPrincipalId"],
        )

    def test_round2_hardening_and_repair_packets_exist_and_are_complete(self):
        req_dir = REPO_ROOT / "tools" / "governance" / "hr-change-requests"

        r2 = json.loads((req_dir / "hr-round2-agents-md-hardening-pack.json").read_text(encoding="utf-8"))
        self.assertEqual(len(r2["four_hardening_rules"]), 4)
        self.assertEqual(len(r2["target_agents"]), 7)
        self.assertEqual(r2["hygiene_cap"]["AGENTS.md_max_lines"], 150)

        repair = json.loads((req_dir / "hr-bip-single-platform-dist-v1-repair.json").read_text(encoding="utf-8"))
        self.assertEqual(repair["workflow_definition_key"], "hr_bip_definition_repair_v1")
        self.assertEqual(repair["target_workflow_definition_key"], "single_platform_dist_v1")
        self.assertGreaterEqual(len(repair["required_definition_changes"]), 4)

        l4_patch = json.loads((req_dir / "hr-l4-circuit-breaker-patch.json").read_text(encoding="utf-8"))
        self.assertEqual(l4_patch["target_scheduler_job_name"], "HR L4 治理层")
        self.assertIn("/api/circuit-breaker", l4_patch["additive_prompt_text"])


if __name__ == "__main__":
    unittest.main()
