"""Governance flow v9 (workbench-first) mechanical checks.

Additive test suite: validates the archived production baselines (v8, blog
v10), the v9 definition proposal, and the v9 M4 conformance record. Encodes
the three new v9 policy rules as deterministic checks: control-plane
thinning (no inline body carriers on evidence edges), workbench-first
routing traces in node instructions, and the git-committed acceptance gate.
Symbol isolation is enforced mechanically: production node instructions must
not contain formal/mathematical tokens; traces live in the conformance
record only.

Pure standard library; follows the existing conformance test conventions.
"""
from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVES = ROOT / "archives/workflow-definitions"
V9_PATH = ARCHIVES / "global-stall-governance-recovery-v1/v9-workbench-first.json"
M4_RECORD_PATH = ROOT / "docs/conformance/global-stall-governance-recovery-v9-m4.json"

RETURN_REQUIRED = [
    "rootCauseNodeVisitId",
    "reasonCode",
    "reason",
    "returnReason",
    "missingEvidence",
]
INLINE_CARRIER_FIELDS = {
    "body",
    "bodyBase64",
    "content",
    "bytes",
    "data",
    "payloadBase64",
    "text",
    "outline",
    "base64",
}
# Formal/mathematical tokens banned from production node instructions.
# NOTE: provisioner/engineering output field names (e.g. budgetDelta) are NOT
# formal tokens — they name real JSON fields the executor must assert on.
FORMAL_TOKEN_PATTERNS = (
    re.compile(r"sorryAx"),
    re.compile(r"\btheorem\b"),
    re.compile(r"[∀∃∈⊢]"),
    re.compile(r"\bWorkbenchArtifact\."),
    re.compile(r"\bAgentWorkflow\."),
    re.compile(r"\blean_binding\b"),
    re.compile(r"\bthin_control_plane\b"),
    re.compile(r"\bprovision_idempotent_unique\b"),
    re.compile(r"\bkernel_invariant_preservation\b"),
    re.compile(r"\bartifact_exchange_soundness\b"),
    re.compile(r"\bgit_backed_deployment\b"),
)


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m4 = load_module(
    "validate_workflow_conformance_m4",
    ROOT / ".agents/tools/validate_workflow_conformance_m4.py",
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


class ArchivedBaselineTests(unittest.TestCase):
    def test_v8_archive_parses_and_carries_digest(self):
        data = load_json(ARCHIVES / "global-stall-governance-recovery-v1/v8-published.json")
        self.assertEqual(data["version_number"], 8)
        self.assertEqual(data["version_status"], "PUBLISHED")
        self.assertRegex(data["definition_digest"], r"^[0-9a-f]{64}$")
        keys = {n["node_key"] for n in data["nodes"]}
        self.assertEqual(keys, {"step_1", "step_2", "step_3", "done"})

    def test_blog_v10_archive_marked_transitional(self):
        data = load_json(ARCHIVES / "blog-publishing/v10-published.json")
        self.assertEqual(data["version_number"], 10)
        self.assertEqual(data["version_status"], "PUBLISHED")
        self.assertIn("transitional", data["note"])
        self.assertRegex(data["definition_digest"], r"^[0-9a-f]{64}$")


class V9DefinitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = load_json(V9_PATH)
        graph = cls.doc["authoring"]["replaceDraftGraph"]
        cls.nodes = {n["node_key"]: n for n in graph["nodes"]}
        cls.transitions = {t["transition_key"]: t for t in graph["transitions"]}

    def test_graph_integrity(self):
        self.assertEqual(set(self.nodes), {"step_1", "step_2", "step_3", "done"})
        self.assertEqual(
            set(self.transitions), {"advance_1", "advance_2", "advance_3", "return_3_2"}
        )
        self.assertEqual(self.transitions["return_3_2"]["transition_effect"], "RETURN")
        self.assertEqual(self.transitions["return_3_2"]["source_node_key"], "step_3")
        self.assertEqual(self.transitions["return_3_2"]["target_node_key"], "step_2")
        self.assertEqual(self.nodes["done"]["node_type"], "TERMINAL")
        self.assertIsNone(self.nodes["done"]["assignee_ref_type"])
        # step_3 is the review/acceptance node and must keep its return path.
        self.assertIsNotNone(self.nodes["step_3"]["instructions"])

    def test_return_edge_schema_engine_aligned_unchanged(self):
        schema = self.transitions["return_3_2"]["submission_schema"]
        self.assertEqual(schema["required"], RETURN_REQUIRED)
        self.assertTrue(schema["additionalProperties"] is False)
        self.assertIn("rootCauseNodeVisitId", schema["properties"])

    def test_evidence_edges_declare_non_null_schemas(self):
        for key in ("advance_2", "advance_3"):
            schema = self.transitions[key]["submission_schema"]
            self.assertIsInstance(schema, dict)
            self.assertTrue(schema.get("additionalProperties") is False)
            self.assertTrue(schema.get("required"))

    def test_no_inline_body_carriers_on_evidence_edges(self):
        for key in ("advance_2", "advance_3"):
            props = self.transitions[key]["submission_schema"]["properties"]
            overlap = INLINE_CARRIER_FIELDS & set(props)
            self.assertEqual(overlap, set(), f"{key} carries inline carriers: {overlap}")

    def test_git_committed_acceptance_gate_fields(self):
        adv2 = self.transitions["advance_2"]["submission_schema"]
        self.assertIn("gitBranchOrPrUrl", adv2["required"])
        self.assertIn("gitCommitSha", adv2["required"])
        self.assertRegex(adv2["properties"]["gitCommitSha"]["pattern"], r"40")
        self.assertEqual(adv2["properties"]["testExitCodeZero"]["const"], True)
        adv3 = self.transitions["advance_3"]["submission_schema"]
        self.assertIn("gitBranchOrPrUrl", adv3["required"])
        self.assertIn("controlPlaneCheck", adv3["required"])

    def test_control_plane_thinning_red_line_in_instructions(self):
        for key in ("step_2", "step_3"):
            text = self.nodes[key]["instructions"]
            self.assertIn("4096", text, f"{key} must state the 4096-byte bound")
            self.assertIn("Base64", text, f"{key} must forbid inline Base64")

    def test_workbench_first_routing_traces_in_instructions(self):
        step1 = self.nodes["step_1"]["instructions"]
        step2 = self.nodes["step_2"]["instructions"]
        self.assertIn("工作台优先", step1)
        self.assertIn("tools/workbench-provisioner", step2)
        self.assertIn("12ebeadb5aa04b9425b2eafb1e5e47e8918b4c06", step2)
        self.assertIn("packages/transport-morphism", step2)
        self.assertIn("5d0ef12edd5d718d82eb6c7b1e1ab9d7c8c3e805", step2)
        self.assertIn("EMPTY_ARTIFACT", step2)
        self.assertIn("ROOT_MISMATCH", step2)

    def test_cross_domain_dispatch_and_r3_escalation_preserved(self):
        step2 = self.nodes["step_2"]["instructions"]
        self.assertIn("idx_drb_single_owner", step2)
        self.assertIn("DOMAIN_OWNER", step2)
        self.assertIn("OWNER_PENDING", step2)
        self.assertIn("R3", step2)
        self.assertIn("28660335", step2)

    def test_symbol_isolation_in_node_instructions(self):
        for key in ("step_1", "step_2", "step_3"):
            text = self.nodes[key]["instructions"] or ""
            for pattern in FORMAL_TOKEN_PATTERNS:
                self.assertIsNone(
                    pattern.search(text),
                    f"{key} instructions leak formal token {pattern.pattern!r}",
                )

    def test_return_schema_in_def_matches_record(self):
        record = load_json(M4_RECORD_PATH)
        def_return = self.transitions["return_3_2"]["submission_schema"]
        record_edges = {e["transition_key"]: e for e in record["edges"]}
        record_return = record_edges["return_3_2"]["submission_schema"]
        self.assertEqual(def_return["required"], record_return["required"])


class V9ConformanceRecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = load_json(M4_RECORD_PATH)
        cls.result = m4.validate(cls.record)

    def test_m4_validator_passes(self):
        self.assertTrue(self.result["valid"], self.result["errors"])
        self.assertEqual(self.result["verdict"], "PASS")

    def test_bound_to_current_primitives_main(self):
        self.assertEqual(
            self.record["lean_binding"]["primitives_main_sha"],
            "e46a165cf7f9b7504a34029c3b1aef667ba04837",
        )

    def test_implementation_revision_is_full_sha(self):
        self.assertRegex(self.record["implementation_revision"], r"^[0-9a-f]{40}$")

    def test_review_node_has_return_edge_in_record(self):
        edges = {e["transition_key"]: e for e in self.record["edges"]}
        self.assertEqual(edges["return_3_2"]["effect"], "RETURN")
        review_nodes = {n["node_key"] for n in self.record["nodes"] if n["review_or_acceptance"]}
        self.assertEqual(review_nodes, {"step_3"})


if __name__ == "__main__":
    unittest.main()
