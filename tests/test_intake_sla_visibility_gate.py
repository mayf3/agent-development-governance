"""Unit tests for the Module 25 intake-SLA & assistance-visibility gate."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "governance"))
from check_intake_sla_visibility_gate import evaluate_intake_sla_visibility  # noqa: E402

REQUEST_PATH = ROOT / "tools" / "governance" / "cto-workbench-requests" / "svc-workflow-intake-sla-and-assistance-visibility-v1-request.json"


class TestIntakeSlaVisibilityGate(unittest.TestCase):
    def test_published_request_passes(self):
        payload = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        result = evaluate_intake_sla_visibility(payload)
        self.assertTrue(result["passed"], result["violations"])

    def test_missing_sla_subtask_fails(self):
        payload = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        payload["required_subtasks"] = [
            t for t in payload["required_subtasks"] if "intake_sla" not in t
        ]
        result = evaluate_intake_sla_visibility(payload)
        self.assertFalse(result["passed"])
        self.assertIn("SLA_SUBTASK_MISSING", result["violations"])

    def test_missing_visibility_subtask_fails(self):
        payload = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        payload["required_subtasks"] = [
            t for t in payload["required_subtasks"]
            if not ("assistance" in t or "协助单" in t)
        ]
        result = evaluate_intake_sla_visibility(payload)
        self.assertFalse(result["passed"])
        self.assertIn("VISIBILITY_SUBTASK_MISSING", result["violations"])

    def test_gates_below_seven_fails(self):
        payload = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        payload["mandatory_7_gates"] = payload["mandatory_7_gates"][:5]
        result = evaluate_intake_sla_visibility(payload)
        self.assertFalse(result["passed"])
        self.assertIn("MANDATORY_GATES_BELOW_SEVEN", result["violations"])

    def test_missing_sla_gate_fails(self):
        payload = json.loads(REQUEST_PATH.read_text(encoding="utf-8"))
        payload["mandatory_7_gates"] = [
            g for g in payload["mandatory_7_gates"]
            if "intake_sla_escalate" not in g
        ]
        result = evaluate_intake_sla_visibility(payload)
        self.assertFalse(result["passed"])
        self.assertIn("SLA_GATE_MISSING", result["violations"])


if __name__ == "__main__":
    unittest.main()
