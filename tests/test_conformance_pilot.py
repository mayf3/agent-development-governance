from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = load_module(
    "validate_conformance_record",
    ROOT / ".agents/tools/validate_conformance_record.py",
)

CURRENT_MODEL_REV = "e7162c3f9a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d"
CURRENT_IMPL_REV = "94349f110a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d"
OLD_MODEL_REV = "ab340f6000000000000000000000000000000000"


def make_valid_receipt() -> dict:
    return {
        "schema_version": 1,
        "pilot_id": "conformance-pilot-v1",
        "spec_revision": "spec-pilot-v1",
        "model_revision": CURRENT_MODEL_REV,
        "implementation_revision": CURRENT_IMPL_REV,
        "mapping_revision": CURRENT_IMPL_REV,
        "verifier_revision": "gov-pilot-v1",
        "toolchain": {
            "lean_version": "Lean (version 4.19.0, arm64-apple-darwin25.0.0)",
            "plausible_commit": "77e08eddc486491d7b9e470926b3dbe50319451a",
        },
        "claims": [
            {
                "claim_id": "pilot1_single_dispatch_model",
                "pilot": "human_reply_dispatch_correlation",
                "tool_name": "Lean 4.19.0 kernel + ClaimBindings",
                "witness_kind": "PARAMETRIZED_INFINITE",
                "proposition_binding": {
                    "expected_claim": "PilotVerification.ClaimBindings.ExpectedClaim_SingleDispatchAtMostOne",
                    "submitted_theorem": "ZeroOpsMerge.HumanScope.single_dispatch_scope_at_most_one_lane",
                    "claim_relation": "EXACT_MATCH",
                    "axioms": ["Classical.choice", "propext"],
                    "sorry_free": True,
                },
                "samples_run": 1,
                "antecedent_hits": 1,
                "tool_observation": "PROVEN",
                "fixture_expectation": "EXPECTED_PASS",
                "governance_verdict": "MODEL_PROVEN",
                "side_effects_compared": {"checked": False, "matched": True},
                "coordinates": {
                    "model_revision": CURRENT_MODEL_REV,
                    "implementation_revision": CURRENT_IMPL_REV,
                },
            },
            {
                "claim_id": "pilot1_human_reply_diff",
                "pilot": "human_reply_dispatch_correlation",
                "tool_name": "dsh-conformance-pilot differential harness",
                "witness_kind": "FINITE_EXHAUSTIVE",
                "proposition_binding": {
                    "expected_claim": "PilotVerification.ClaimBindings.ExpectedClaim_EarlyReplyConvergesWithoutDuplicateCard",
                    "submitted_theorem": "ZeroOpsMerge.HumanLifecycle.guarded_early_reply_and_watchdog_converge",
                    "claim_relation": "EXACT_MATCH",
                    "axioms": ["propext"],
                    "sorry_free": True,
                },
                "samples_run": 120,
                "antecedent_hits": 120,
                "tool_observation": "DIFFERENTIAL_MATCH",
                "fixture_expectation": "EXPECTED_PASS",
                "governance_verdict": "IMPLEMENTATION_CONFORMANT",
                "scope": "fixture:120 reply schedules",
                "side_effects_compared": {"checked": True, "matched": True, "effects": ["emittedCards", "consumedReplyIds"]},
                "coordinates": {
                    "model_revision": CURRENT_MODEL_REV,
                    "implementation_revision": CURRENT_IMPL_REV,
                },
            },
            {
                "claim_id": "neg_control_vacuous_guard",
                "pilot": "governance_negative_control",
                "tool_name": "Plausible.Testable.checkIO",
                "witness_kind": "BOUNDED_PBT",
                "proposition_binding": {
                    "expected_claim": "NONE",
                    "submitted_theorem": "NONE",
                    "claim_relation": "NOT_APPLICABLE",
                    "axioms": [],
                    "sorry_free": True,
                },
                "samples_run": 100,
                "antecedent_hits": 0,
                "tool_observation": "GAVE_UP",
                "fixture_expectation": "EXPECTED_VACUOUS",
                "governance_verdict": "INSUFFICIENT_COVERAGE_VACUOUS",
                "side_effects_compared": {"checked": False, "matched": False},
                "coordinates": {
                    "model_revision": CURRENT_MODEL_REV,
                    "implementation_revision": CURRENT_IMPL_REV,
                },
            },
        ],
        "aggregate": {
            "verdict": "VERIFIED",
            "positive_claims_total": 2,
            "positive_claims_verified": 2,
            "negative_controls_passed": 1,
        },
    }


def kernel_fixture():
    model = make_valid_receipt()["claims"][0]
    return json.dumps({
        "schemaVersion": "verification-evidence/v1",
        "producer": {"repo": "local/hr-self-healing", "revision": CURRENT_MODEL_REV},
        "checks": [{"claimId": model["claim_id"], "evidenceClass": "KERNEL_PROOF",
                    "subjectOutcome": "PROOF_ESTABLISHED", "expectedOutcome": "PROOF_ESTABLISHED",
                    "gateVerdict": "PASS", "details": {
                        "bindingChecked": True, "axiomAuditPassed": True,
                        "claimSha256": hashlib.sha256(model["proposition_binding"]["expected_claim"].encode()).hexdigest(),
                        "theorem": model["proposition_binding"]["submitted_theorem"],
                        "axioms": model["proposition_binding"]["axioms"]}}],
    }).encode()


def adapter_fixture():
    model = make_valid_receipt()["claims"][1]
    return json.dumps({
        "schemaVersion": "verification-evidence/v1",
        "producer": {"repo": "fixture/adapter", "revision": CURRENT_IMPL_REV},
        "checks": [{"claimId": model["claim_id"], "evidenceClass": "DIFFERENTIAL_TEST",
                    "subjectOutcome": "NO_COUNTEREXAMPLE_WITHIN_BOUND",
                    "expectedOutcome": "NO_COUNTEREXAMPLE_WITHIN_BOUND", "gateVerdict": "PASS",
                    "details": {"adapterKind": "IMPLEMENTATION", "adapterId": model["tool_name"],
                    "claimSha256": hashlib.sha256(model["proposition_binding"]["expected_claim"].encode()).hexdigest(),
                    "modelRevision": CURRENT_MODEL_REV, "implementationRevision": CURRENT_IMPL_REV,
                    "mappingRevision": CURRENT_IMPL_REV, "scope": model["scope"], "witnessKind": model["witness_kind"],
                    "criticalEffects": ["emittedCards", "consumedReplyIds"], "criticalEffectsMatched": True,
                    "samplesTried": 120, "premiseSatisfied": 120}}],
    }).encode()


def admission(receipt, **overrides):
    evidence = kernel_fixture()
    adapter = adapter_fixture()
    expected = {
        "adapter_receipt": adapter, "adapter_receipt_sha256": hashlib.sha256(adapter).hexdigest(),
        "adapter_producer": "fixture/adapter", "adapter_revision": CURRENT_IMPL_REV,
        "expected_model_revision": CURRENT_MODEL_REV, "expected_implementation_revision": CURRENT_IMPL_REV,
        "expected_mapping_revision": CURRENT_IMPL_REV, "expected_verifier_revision": "gov-pilot-v1",
        "expected_spec_revision": "spec-pilot-v1", "kernel_receipt": evidence,
        "kernel_receipt_sha256": hashlib.sha256(evidence).hexdigest(), "kernel_producer": "local/hr-self-healing",
    }
    return validator.validate_conformance_receipt(receipt, **{**expected, **overrides})


class ConformancePilotGovernanceTest(unittest.TestCase):
    def test_model_proven_requires_independent_exact_receipt(self):
        for kwargs in [
            {"kernel_receipt": None}, {"kernel_receipt_sha256": "0" * 64},
            {"kernel_producer": "mayf3/primitives"}, {"expected_model_revision": CURRENT_MODEL_REV[:7]},
            {"expected_verifier_revision": None}, {"expected_spec_revision": "spec-pil"},
            {"required_claims": ("independent-missing-control",)},
        ]:
            with self.subTest(kwargs=kwargs):
                self.assertFalse(admission(make_valid_receipt(), **kwargs)["valid"])
        r = make_valid_receipt()
        r["claims"][0]["proposition_binding"]["submitted_theorem"] = "Other.safe"
        self.assertFalse(admission(r)["valid"])

    def test_same_name_and_theorem_cannot_change_frozen_statement(self):
        r = make_valid_receipt()
        r["claims"][0]["proposition_binding"]["expected_claim"] = "entirely different contract"
        self.assertFalse(admission(r)["valid"])
        self.assertFalse(admission(make_valid_receipt(), expected_claim_sha256={
            "pilot1_single_dispatch_model": "1" * 64})["valid"])

    def test_differential_requires_external_adapter_identity_and_scope(self):
        for overrides in [{"adapter_receipt": None}, {"adapter_receipt_sha256": "b" * 64}]:
            self.assertFalse(admission(make_valid_receipt(), **overrides)["valid"])
        for patch in [{"tool_name": "No actual adapter"}, {"scope": "all imaginable workloads"},
                      {"side_effects_compared": {"checked": True, "matched": True, "effects": ["status only"]}}]:
            r = make_valid_receipt()
            r["claims"][1].update(patch)
            self.assertFalse(admission(r)["valid"])
        r = make_valid_receipt()
        r["claims"] = [r["claims"][0]]
        r["aggregate"].update(positive_claims_total=1, positive_claims_verified=1, negative_controls_passed=0)
        self.assertTrue(admission(r, required_model_proofs=("pilot1_single_dispatch_model",))["valid"])
        self.assertFalse(admission(r, required_differential=("pilot1_human_reply_diff",))["valid"])

    def test_finite_and_negative_claims_have_distinct_success_criteria(self):
        for row, patch in [(1, {"tool_observation": "SUCCESS_NO_PROOF"}),
                           (1, {"antecedent_hits": 900}),
                           (2, {"tool_observation": "SUCCESS_NO_PROOF"})]:
            r = make_valid_receipt()
            r["claims"][row].update(patch)
            self.assertFalse(admission(r)["valid"])

    def test_model_gate_cannot_be_downgraded_to_an_implementation_match(self):
        r = make_valid_receipt()
        model_id = r["claims"][0]["claim_id"]
        self.assertTrue(admission(r, required_model_proofs=(model_id,))["valid"])
        r["claims"][0] = {**r["claims"][1], "claim_id": model_id}
        self.assertFalse(admission(r, required_model_proofs=(model_id,))["valid"])

    def test_one_claim_can_require_both_kernel_and_actual_adapter_evidence(self):
        r = make_valid_receipt()
        proof, comparison = r["claims"][:2]
        key = proof["claim_id"]
        text = proof["proposition_binding"]["expected_claim"]
        digest = hashlib.sha256(text.encode()).hexdigest()
        comparison["claim_id"] = key
        comparison["proposition_binding"]["expected_claim"] = text
        lower = json.loads(adapter_fixture())
        lower["checks"][0]["claimId"] = key
        lower["checks"][0]["details"]["claimSha256"] = digest
        data = json.dumps(lower).encode()
        pins = dict(adapter_receipt=data, adapter_receipt_sha256=hashlib.sha256(data).hexdigest(),
                    expected_claim_sha256={key: digest}, required_model_proofs=(key,), required_differential=(key,))
        result = admission(r, **pins)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["summary"]["positive_claims_verified"], 2)
        r["claims"].append(copy.deepcopy(comparison))
        r["aggregate"].update(positive_claims_total=3, positive_claims_verified=3)
        self.assertFalse(admission(r, **pins)["valid"])
        r["claims"].pop()
        comparison["proposition_binding"]["expected_claim"] = text + " "
        self.assertFalse(admission(r, **pins)["valid"])

    def test_all_claim_coordinates_must_match_aggregate(self):
        r = make_valid_receipt()
        del r["claims"][0]["coordinates"]["model_revision"]
        self.assertFalse(admission(r)["valid"])

    def test_valid_receipt_accepted_when_coordinates_match(self) -> None:
        receipt = make_valid_receipt()
        res = admission(
            receipt,
            expected_model_revision=CURRENT_MODEL_REV,
            expected_implementation_revision=CURRENT_IMPL_REV,
            expected_spec_revision="spec-pilot-v1",
        )
        self.assertTrue(res["valid"], res["errors"])
        self.assertEqual("VERIFIED", res["effective_verdict"])

    def test_negative_control_a_plausible_no_counterexample_masquerading_as_model_proven(self) -> None:
        """Plausible SUCCESS_NO_PROOF must never masquerade as MODEL_PROVEN."""
        receipt = make_valid_receipt()
        bad = copy.deepcopy(receipt["claims"][0])
        bad["claim_id"] = "fake_plausible_proven"
        bad["tool_name"] = "Plausible.Testable.checkIO"
        bad["witness_kind"] = "BOUNDED_PBT"
        bad["tool_observation"] = "SUCCESS_NO_PROOF"
        bad["governance_verdict"] = "MODEL_PROVEN"
        receipt["claims"].append(bad)
        receipt["aggregate"]["positive_claims_total"] = 3
        receipt["aggregate"]["positive_claims_verified"] = 3

        res = admission(
            receipt,
            expected_model_revision=CURRENT_MODEL_REV,
            expected_implementation_revision=CURRENT_IMPL_REV,
        )
        self.assertFalse(res["valid"])
        self.assertTrue(any("INVALID_PROMOTION" in e for e in res["errors"]), res["errors"])

    def test_negative_control_b_negated_or_true_theorem_masquerading_as_p(self) -> None:
        """Substituting ¬P or `True` must fail proposition binding gate."""
        for bad_rel in ("NEGATED_P", "SUBSTITUTED_TRUE"):
            receipt = make_valid_receipt()
            receipt["claims"][0]["proposition_binding"]["claim_relation"] = bad_rel
            res = admission(
                receipt,
                expected_model_revision=CURRENT_MODEL_REV,
                expected_implementation_revision=CURRENT_IMPL_REV,
            )
            self.assertFalse(res["valid"], f"Expected {bad_rel} rejection")
            self.assertTrue(any("PROPOSITION_BINDING_MISMATCH" in e for e in res["errors"]), res["errors"])

    def test_negative_control_c_zero_antecedent_hits_masquerading_as_verified(self) -> None:
        """antecedent_hits = 0 must never pass as IMPLEMENTATION_CONFORMANT / VERIFIED."""
        receipt = make_valid_receipt()
        receipt["claims"][1]["antecedent_hits"] = 0
        res = admission(
            receipt,
            expected_model_revision=CURRENT_MODEL_REV,
            expected_implementation_revision=CURRENT_IMPL_REV,
        )
        self.assertFalse(res["valid"])
        self.assertTrue(any("VACUOUS_COVERAGE" in e for e in res["errors"]), res["errors"])

    def test_negative_control_d_old_revision_receipt_masquerading_as_current(self) -> None:
        """Receipt computed at older revision ab340f6 must be rejected as STALE."""
        receipt = make_valid_receipt()
        receipt["model_revision"] = OLD_MODEL_REV
        res = admission(
            receipt,
            expected_model_revision=CURRENT_MODEL_REV,
            expected_implementation_revision=CURRENT_IMPL_REV,
        )
        self.assertFalse(res["valid"])
        self.assertEqual("STALE", res["effective_verdict"])
        self.assertTrue(any("STALE_COORDINATE" in e for e in res["errors"]), res["errors"])

    def test_negative_control_e_side_effect_drift_with_matching_final_state_rejected(self) -> None:
        """Matching final phase with mismatched side effects (e.g. duplicate card) must fail."""
        receipt = make_valid_receipt()
        receipt["claims"][1]["side_effects_compared"] = {
            "checked": True,
            "matched": False,
            "final_state_matched": True,
            "model_cards_emitted": 1,
            "impl_cards_emitted": 2,
        }
        res = admission(
            receipt,
            expected_model_revision=CURRENT_MODEL_REV,
            expected_implementation_revision=CURRENT_IMPL_REV,
        )
        self.assertFalse(res["valid"])
        self.assertTrue(any("SIDE_EFFECT_DRIFT" in e for e in res["errors"]), res["errors"])

    def test_conformance_schema_exists_and_valid_json(self) -> None:
        schema = json.loads(
            (ROOT / ".agents/schemas/conformance-receipt.schema.json").read_text(encoding="utf-8")
        )
        self.assertEqual("urn:mayf3:agent-development-governance:conformance-receipt:v1", schema["$id"])


if __name__ == "__main__":
    unittest.main()
