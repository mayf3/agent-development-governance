"""M4 workflow-conformance declaration tests: positive control, negative
controls for each admission rule, and stale-binding invalidation.

Follows the existing conformance-pilot test conventions (in-process module
load, fixture-driven, validator exit codes asserted)."""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/conformance_m4"
MERGED_MAIN = "0f1d70c7a31e6c4645711fd92ed2dac7ddb9e46f"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m4 = load_module(
    "validate_workflow_conformance_m4",
    ROOT / ".agents/tools/validate_workflow_conformance_m4.py",
)


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def codes(res):
    return {e["code"] for e in res["errors"]}


class PositiveControl(unittest.TestCase):
    def test_valid_declaration_passes(self):
        res = m4.validate(load_fixture("valid.json"))
        self.assertTrue(res["valid"], res)
        self.assertEqual(res["verdict"], "PASS")


class HardRuleNegatives(unittest.TestCase):
    def test_evidence_edge_null_schema_rejected(self):
        res = m4.validate(load_fixture("evidence_edge_null_schema.json"))
        self.assertFalse(res["valid"])
        self.assertIn("EVIDENCE_EDGE_NULL_SCHEMA", codes(res))
        self.assertIn("HINT_BIAS", codes(res), "executorHints bias must be caught on the same edge")

    def test_missing_return_edge_rejected(self):
        res = m4.validate(load_fixture("missing_return_edge.json"))
        self.assertFalse(res["valid"])
        self.assertIn("MISSING_RETURN_EDGE", codes(res))

    def test_missing_lean_binding_rejected(self):
        res = m4.validate(load_fixture("missing_lean_binding.json"))
        self.assertFalse(res["valid"])
        expected = {"INVALID_PRIMITIVES_SHA", "LEAN_THEOREMS_EMPTY",
                    "AXIOM_AUDIT_INVALID", "MISSING_HONEST_BOUNDARY"}
        self.assertTrue(expected <= codes(res), codes(res))


class StaleBindingInvalidation(unittest.TestCase):
    def test_old_primitives_sha_auto_invalidates(self):
        res = m4.validate(load_fixture("stale_binding.json"),
                          expected_primitives_sha=MERGED_MAIN)
        self.assertFalse(res["valid"])
        self.assertIn("STALE_LEAN_BINDING", codes(res))

    def test_current_sha_accepted(self):
        res = m4.validate(load_fixture("stale_binding.json"),
                          expected_primitives_sha="cdd3581f00000000000000000000000000000000")
        self.assertTrue(res["valid"], res)

    def test_implementation_drift_invalidates(self):
        res = m4.validate(load_fixture("valid.json"),
                          expected_implementation_sha="bbbb2222bbbb2222bbbb2222bbbb2222bbbb2222")
        self.assertFalse(res["valid"])
        self.assertIn("STALE_IMPLEMENTATION_BINDING", codes(res))


class CliExitCodes(unittest.TestCase):
    def test_cli_exit_codes(self):
        self.assertEqual(m4.main(["--declaration", str(FIXTURES / "valid.json")]), 0)
        self.assertEqual(m4.main(["--declaration", str(FIXTURES / "evidence_edge_null_schema.json")]), 1)
        self.assertEqual(
            m4.main(["--declaration", str(FIXTURES / "valid.json"),
                     "--expected-primitives-sha", "c" * 40]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
