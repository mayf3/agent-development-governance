import hashlib
import importlib.util
import json
from pathlib import Path
import unittest


TOOL = Path(__file__).resolve().parents[1] / ".agents/tools/validate_verification_evidence.py"
spec = importlib.util.spec_from_file_location("verification_evidence", TOOL)
evidence = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evidence)

REV = "a" * 40
CLAIM = "reply-isolation"


def check(kind, outcome, details):
    return {"claimId": CLAIM, "evidenceClass": kind, "subjectOutcome": outcome,
            "expectedOutcome": outcome, "gateVerdict": "PASS", "details": details}


def proof():
    return check("KERNEL_PROOF", "PROOF_ESTABLISHED", {
        "bindingChecked": True, "axiomAuditPassed": True,
        "theorem": "Checks.boundIsolation", "axioms": ["propext"],
    })


def receipt(*checks):
    return {"schemaVersion": "verification-evidence/v1", "checks": list(checks),
            "producer": {"repo": "mayf3/primitives", "revision": REV}}


def admit(record, required=(), revision=REV, digest=None, producer="mayf3/primitives"):
    data = json.dumps(record, separators=(",", ":")).encode()
    return evidence.admit(data, revision, digest or hashlib.sha256(data).hexdigest(), required, producer)


class VerificationEvidenceTests(unittest.TestCase):
    def test_positive_controls_and_kernel_acceptance(self):
        controls = [
            proof(), check("NEGATIVE_CONTROL", "EXPECTED_REJECTION", {}),
            check("NEGATIVE_CONTROL", "NO_PREMISE_HIT_IN_SAMPLES", {"premiseSatisfied": 0}),
            check("RANDOM_PROPERTY_TEST", "NO_COUNTEREXAMPLE_WITHIN_BOUND", {"premiseSatisfied": 6}),
        ]
        controls[2]["claimId"] = "zero-hit-control"
        self.assertEqual(admit(receipt(*controls), [CLAIM]), {CLAIM})

    def test_finite_evidence_cannot_replace_exact_model_proof(self):
        for kind in ["RANDOM_PROPERTY_TEST", "BOUNDED_ENUMERATION", "DIFFERENTIAL_TEST"]:
            row = check(kind, "NO_COUNTEREXAMPLE_WITHIN_BOUND", {"premiseSatisfied": 6})
            self.assertEqual(admit(receipt(row)), set())
            with self.assertRaisesRegex(ValueError, "missing kernel proof"):
                admit(receipt(row), [CLAIM])
            row.update(subjectOutcome="PROOF_ESTABLISHED", expectedOutcome="PROOF_ESTABLISHED")
            with self.assertRaisesRegex(ValueError, "cannot pass"):
                admit(receipt(row))

    def test_kernel_claim_binds_theorem_subject_and_allowed_axioms(self):
        for key, value in [
            ("bindingChecked", False), ("axiomAuditPassed", False), ("bindingChecked", 1),
            ("theorem", ""), ("axioms", ["sorryAx"]), ("axioms", "propext"),
        ]:
            with self.subTest(field=key, value=value):
                row = proof()
                row["details"][key] = value
                with self.assertRaisesRegex(ValueError, "binding or inadmissible"):
                    admit(receipt(row))
        with self.assertRaisesRegex(ValueError, "missing kernel proof"):
            admit(receipt(proof()), ["different-claim"])

    def test_no_false_greens_on_vacuity_tool_failure_or_expected_mismatch(self):
        for n in [0, -1, True, "1", None]:
            with self.assertRaisesRegex(ValueError, "eligible cases"):
                admit(receipt(check("RANDOM_PROPERTY_TEST", "NO_COUNTEREXAMPLE_WITHIN_BOUND",
                                    {"premiseSatisfied": n})))
        row = check("NEGATIVE_CONTROL", "EXPECTED_REJECTION", {})
        for patch in [{"expectedOutcome": "COUNTEREXAMPLE_FOUND"}, {"gateVerdict": "FAIL"}]:
            with self.assertRaisesRegex(ValueError, "disagree"):
                admit(receipt({**row, **patch}))
        for outcome in ["TIMEOUT", "TOOL_ERROR", "NOT_RUN", "UNKNOWN"]:
            with self.assertRaisesRegex(ValueError, "cannot pass"):
                admit(receipt(check("NEGATIVE_CONTROL", outcome, {})))

    def test_binding_to_independent_producer_and_receipt(self):
        valid = receipt(proof())
        with self.assertRaisesRegex(ValueError, "revision differs"):
            admit(valid, revision="b"*40)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            admit(valid, digest="0"*64)
        valid["producer"]["repo"] = "local/hr-self-healing"
        self.assertEqual(admit(valid, producer="local/hr-self-healing"), {CLAIM})
        with self.assertRaisesRegex(ValueError, "repository/revision"):
            admit(valid)

    def test_duplicate_evidence_or_extra_policy_fields_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate evidence"):
            admit(receipt(proof(), proof()))
        for value in [{**receipt(proof()), "promoted": True}, receipt({**proof(), "promoted": True})]:
            with self.assertRaisesRegex(ValueError, "fields"):
                admit(value)

    def test_empty_unversioned_and_duplicate_json_do_not_admit(self):
        for value in [receipt(), {**receipt(proof()), "schemaVersion": "other"}]:
            with self.assertRaises(ValueError):
                admit(value)
        data = b'{"schemaVersion":"A","schemaVersion":"B"}'
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            evidence.admit(data, REV, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
