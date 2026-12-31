from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/legacy_authority_retirement"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load module {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


transition = load_module(
    "validate_spec_transition",
    ROOT / ".agents/tools/validate_spec_transition.py",
)


def load_fixture(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class LegacyAuthorityRetirementTest(unittest.TestCase):
    def setUp(self) -> None:
        self.base = load_fixture("base.json")
        self.candidate = load_fixture("candidate.json")

    def errors(self, base=None, candidate=None):
        return transition.validate_transition(
            self.base if base is None else base,
            self.candidate if candidate is None else candidate,
        )

    def strict_record(self, spec_id="STRICT_AUTHORITY_V1", status="accepted"):
        record = copy.deepcopy(self.candidate[1])
        record["spec_id"] = spec_id
        record["status"] = status
        record["supersedes"] = []
        record["superseded_by"] = None
        return record

    def proposed_successor_records(self):
        predecessor = self.strict_record("EXAMPLE_AUTHORITY_V1")
        successor = self.strict_record("EXAMPLE_AUTHORITY_V2", "proposed")
        successor["supersedes"] = [predecessor["spec_id"]]
        return [predecessor], [copy.deepcopy(predecessor), successor]

    def test_proposed_successor_can_declare_intent_without_retiring_predecessor(self) -> None:
        base, candidate = self.proposed_successor_records()
        self.assertEqual([], transition.validate_transition(base, candidate))

    def test_historical_registration_cannot_replace_governing_identity(self):
        for status in ("proposed", "accepted"):
            with self.subTest(status=status):
                base, candidate = self.proposed_successor_records()
                if status == "accepted":
                    candidate[1]["status"] = status
                    candidate[0]["status"] = "superseded"
                    candidate[0]["superseded_by"] = candidate[1]["spec_id"]
                self.assertEqual([], self.errors(base, candidate))
                for record in (base[0], candidate[0]):
                    del record["authority_level"]
                    record["original_sha256"] = "a" * 64
                errors = self.errors(base, candidate)
                self.assertTrue(any("not a governing authority" in e for e in errors), errors)

    def test_proposed_successor_cannot_retire_predecessor_early(self) -> None:
        base, candidate = self.proposed_successor_records()
        candidate[0]["status"] = "superseded"
        candidate[0]["superseded_by"] = candidate[1]["spec_id"]
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("cannot retire" in error for error in errors))
        self.assertTrue(any("non-accepted successor" in error for error in errors))

    def test_proposed_successor_cannot_set_predecessor_backlink_early(self) -> None:
        base, candidate = self.proposed_successor_records()
        candidate[0]["superseded_by"] = candidate[1]["spec_id"]
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("must be null while active" in error for error in errors))
        self.assertTrue(any("cannot set predecessor backlink" in error for error in errors))

    def test_accepted_successor_still_requires_atomic_predecessor_transition(self) -> None:
        base, candidate = self.proposed_successor_records()
        candidate[1]["status"] = "accepted"
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("not superseded atomically" in error for error in errors))
        self.assertTrue(any("backlink does not name" in error for error in errors))

    def test_accepted_successor_with_atomic_backlinks_is_valid(self) -> None:
        base, candidate = self.proposed_successor_records()
        candidate[0]["status"] = "superseded"
        candidate[0]["superseded_by"] = candidate[1]["spec_id"]
        candidate[1]["status"] = "accepted"
        self.assertEqual([], transition.validate_transition(base, candidate))

    def test_proposed_successor_cannot_target_nonexistent_predecessor(self) -> None:
        successor = self.strict_record("EXAMPLE_AUTHORITY_V2", "proposed")
        successor["supersedes"] = ["MISSING_AUTHORITY_V1"]
        errors = transition.validate_transition([], [successor])
        self.assertTrue(any("nonexistent base authority" in error for error in errors))

    def test_schema_keeps_active_ids_strict_and_retirement_references_narrow(self) -> None:
        schema = json.loads(
            (ROOT / ".agents/schemas/spec-frontmatter.schema.json").read_text(
                encoding="utf-8"
            )
        )
        strict = schema["$defs"]["strictSpecId"]
        legacy = schema["$defs"]["legacyHistoricalSpecId"]
        self.assertEqual("^[A-Z][A-Z0-9_]*_V[0-9]+$", strict["pattern"])
        self.assertEqual(
            "^[A-Z][A-Z0-9_]*_V[0-9]+_[A-Z][A-Z0-9_]*$",
            legacy["pattern"],
        )
        self.assertEqual(strict["pattern"], legacy["not"]["pattern"])
        overlap_id = "AUTH_V1_COMPONENT_V2"
        self.assertRegex(overlap_id, re.compile(strict["pattern"]))
        self.assertFalse(transition.is_legacy_spec_id(overlap_id))
        self.assertEqual(
            {"$ref": "#/$defs/strictSpecId"},
            schema["properties"]["governed_by"]["items"],
        )
        self.assertEqual(
            [
                {"$ref": "#/$defs/strictSpecId"},
                {"$ref": "#/$defs/legacyHistoricalSpecId"},
            ],
            schema["properties"]["supersedes"]["items"]["oneOf"],
        )
        self.assertEqual(
            {"$ref": "#/$defs/strictSpecId"},
            schema["allOf"][0]["else"]["properties"]["spec_id"],
        )

    def test_arbitrary_uppercase_is_not_a_legacy_reference(self) -> None:
        self.assertFalse(transition.is_legacy_spec_id("UNVERSIONED_AMENDMENT"))
        record = copy.deepcopy(self.candidate[0])
        record["spec_id"] = "UNVERSIONED_AMENDMENT"
        self.assertTrue(transition.validate_metadata(record))

    def test_positive_fixture_closes_whole_legacy_lifecycle(self) -> None:
        self.assertEqual([], self.errors())
        for record in self.candidate:
            self.assertEqual(
                [], transition.validate_metadata(record, record["spec_id"])
            )

    def test_proposed_legacy_id_fails(self) -> None:
        candidate = [copy.deepcopy(self.base[0])]
        candidate[0]["status"] = "proposed"
        errors = self.errors(base=[], candidate=candidate)
        self.assertTrue(any("strict _V<number>" in error for error in errors))
        self.assertTrue(any("invents legacy authority" in error for error in errors))

    def test_accepted_new_legacy_id_fails(self) -> None:
        errors = self.errors(base=[], candidate=copy.deepcopy(self.base))
        self.assertTrue(any("strict _V<number>" in error for error in errors))
        self.assertTrue(any("creates active legacy authority" in error for error in errors))

    def test_legacy_id_cannot_be_new_governed_by_dependency(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[1]["governed_by"] = [candidate[0]["spec_id"]]
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("governed_by contains a non-strict ID" in error for error in errors))

    def test_legacy_successor_fails(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[1]["spec_id"] = "SOME_AUTHORITY_V3_REPLACEMENT"
        candidate[0]["superseded_by"] = "SOME_AUTHORITY_V3_REPLACEMENT"
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("strict _V<number>" in error for error in errors))
        self.assertTrue(any("superseded_by must name a strict successor" in error for error in errors))

    def test_partial_contract_reference_fails(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[1]["supersedes"] = [
            candidate[0]["spec_id"] + "#CTR-001"
        ]
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("invalid whole-authority ID" in error for error in errors))

    def test_missing_old_backlink_fails_atomic_transition(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[0]["superseded_by"] = None
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("backlink does not name" in error for error in errors))

    def test_missing_new_backlink_fails_atomic_transition(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[1]["supersedes"] = []
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("does not backlink superseded authority" in error for error in errors))

    def test_invented_legacy_reference_fails(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[1]["supersedes"] = ["INVENTED_AUTHORITY_V1_HISTORY_AMENDMENT"]
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("supersedes nonexistent base authority" in error for error in errors))

    def test_superseded_without_successor_fails(self) -> None:
        candidate = copy.deepcopy(self.base)
        candidate[0]["status"] = "superseded"
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("must name a strict successor" in error for error in errors))

    def test_retiring_authority_scope_mutation_fails(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[0]["scope"] = ["changed accepted scope"]
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("mutates accepted authority field: scope" in error for error in errors))

    def test_accepted_strict_authority_mutation_and_regression_fail(self) -> None:
        base = [self.strict_record()]
        candidate = copy.deepcopy(base)
        candidate[0]["scope"] = ["changed accepted scope"]
        candidate[0]["status"] = "proposed"
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("mutates accepted authority field: scope" in error for error in errors))
        self.assertTrue(any("forbidden lifecycle transition" in error for error in errors))

    def test_superseded_strict_authority_cannot_reactivate(self) -> None:
        old = self.strict_record("OLD_AUTHORITY_V2", "superseded")
        old["superseded_by"] = "SOME_AUTHORITY_V3"
        successor = self.strict_record("SOME_AUTHORITY_V3")
        successor["supersedes"] = ["OLD_AUTHORITY_V2"]
        base = [old, successor]
        candidate = copy.deepcopy(base)
        candidate[0]["status"] = "accepted"
        candidate[0]["superseded_by"] = None
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("forbidden lifecycle transition" in error for error in errors))

    def test_existing_accepted_authority_cannot_be_mutated_into_successor(self) -> None:
        existing_successor = self.strict_record("SOME_AUTHORITY_V3")
        base = copy.deepcopy(self.base) + [existing_successor]
        candidate = copy.deepcopy(base)
        candidate[0]["status"] = "superseded"
        candidate[0]["superseded_by"] = "SOME_AUTHORITY_V3"
        candidate[1]["supersedes"] = [candidate[0]["spec_id"]]
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("mutates accepted supersedes metadata" in error for error in errors))
        self.assertTrue(any("successor was already normative" in error for error in errors))

    def test_fabricated_superseded_authority_and_nonexistent_successor_fail(self) -> None:
        candidate = [self.strict_record("FABRICATED_AUTHORITY_V1", "superseded")]
        candidate[0]["superseded_by"] = "NEXT_AUTHORITY_V1"
        errors = transition.validate_transition([], candidate)
        self.assertTrue(any("creates already-superseded authority" in error for error in errors))
        self.assertTrue(any("backlinks nonexistent successor" in error for error in errors))

    def test_historical_successor_backlink_cannot_change(self) -> None:
        old = self.strict_record("OLD_AUTHORITY_V2", "superseded")
        old["superseded_by"] = "SOME_AUTHORITY_V3"
        successor = self.strict_record("SOME_AUTHORITY_V3")
        successor["supersedes"] = ["OLD_AUTHORITY_V2"]
        base = [old, successor]
        candidate = copy.deepcopy(base)
        candidate[0]["superseded_by"] = "DOES_NOT_EXIST_V9"
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("mutates historical successor backlink" in error for error in errors))
        self.assertTrue(any("backlinks nonexistent successor" in error for error in errors))

    def test_legacy_path_can_only_shrink_active_set(self) -> None:
        base = copy.deepcopy(self.base)
        second = copy.deepcopy(self.base[0])
        second["spec_id"] = "ANOTHER_AUTHORITY_V1_HISTORICAL_AMENDMENT"
        base.append(second)

        candidate = copy.deepcopy(self.candidate)
        retired_second = copy.deepcopy(second)
        retired_second["status"] = "superseded"
        retired_second["superseded_by"] = "ANOTHER_AUTHORITY_V3"
        successor = copy.deepcopy(self.candidate[1])
        successor["spec_id"] = "ANOTHER_AUTHORITY_V3"
        successor["supersedes"] = [second["spec_id"]]
        candidate.extend([retired_second, successor])
        self.assertEqual([], transition.validate_transition(base, candidate))

        invented = copy.deepcopy(second)
        invented["spec_id"] = "NEW_AUTHORITY_V1_ACTIVE_AMENDMENT"
        candidate.append(invented)
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("active legacy authority" in error for error in errors))


class MultiGenerationChainTest(unittest.TestCase):
    """Raw multi-generation successor chains (v1.0.3).

    Fixtures carry the real consumer graph that the v1.0.1 validator rejected:
    AGENT_REPO_KNOWLEDGE_GOVERNANCE_V1 (raw minimal frontmatter, superseded)
    -> AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V0 (superseded, reciprocal)
    -> AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V1 (accepted, current authority).
    """

    def setUp(self) -> None:
        self.base = load_fixture("../multi_generation_chain/base.json")
        self.candidate = load_fixture("../multi_generation_chain/candidate.json")

    def errors(self, base=None, candidate=None):
        return transition.validate_transition(
            self.base if base is None else base,
            self.candidate if candidate is None else candidate,
        )

    def strict_record(self, spec_id, status="accepted"):
        return {
            "spec_id": spec_id,
            "status": status,
            "spec_kind": "invariant",
            "authority_level": "governing_spec",
            "implementation_authority": "none",
            "scope": ["fixture"],
            "governed_by": [],
            "external_authorities": [],
            "supersedes": [],
            "superseded_by": None,
            "owners": ["fixture-owner"],
        }

    def test_real_consumer_three_generation_chain_is_valid_raw(self) -> None:
        self.assertEqual([], self.errors())
        for record in self.candidate:
            self.assertEqual(
                [], transition.validate_metadata(record, record["spec_id"])
            )

    def test_raw_historical_records_self_transition_is_valid(self) -> None:
        self.assertEqual([], self.errors(base=self.base, candidate=self.base))

    def test_four_generation_chain_is_valid(self) -> None:
        # A accepted -> B superseded -> C superseded -> D accepted, where the
        # raw legacy record B predates the current schema (no array fields).
        a = self.strict_record("EXAMPLE_AUTHORITY_V1")
        b = self.strict_record("EXAMPLE_AUTHORITY_V2", "superseded")
        del b["governed_by"]
        del b["supersedes"]
        b["superseded_by"] = "EXAMPLE_AUTHORITY_V3"
        c = self.strict_record("EXAMPLE_AUTHORITY_V3", "superseded")
        c["supersedes"] = ["EXAMPLE_AUTHORITY_V2"]
        c["superseded_by"] = "EXAMPLE_AUTHORITY_V4"
        d = self.strict_record("EXAMPLE_AUTHORITY_V4")
        d["supersedes"] = ["EXAMPLE_AUTHORITY_V3"]
        base = [a, b, c]
        candidate = [a, copy.deepcopy(b), copy.deepcopy(c), d]
        self.assertEqual([], transition.validate_transition(base, candidate))

    def test_proposed_successor_over_three_generation_chain_is_valid(self) -> None:
        # Preparation state on top of an existing chain: the accepted current
        # authority gains a proposed successor; nothing is retired early.
        a = self.strict_record("EXAMPLE_AUTHORITY_V1")
        b = self.strict_record("EXAMPLE_AUTHORITY_V2", "superseded")
        del b["governed_by"]
        del b["supersedes"]
        b["superseded_by"] = "EXAMPLE_AUTHORITY_V3"
        c = self.strict_record("EXAMPLE_AUTHORITY_V3")
        c["supersedes"] = ["EXAMPLE_AUTHORITY_V2"]
        proposed = self.strict_record("EXAMPLE_AUTHORITY_V4", "proposed")
        proposed["supersedes"] = ["EXAMPLE_AUTHORITY_V3"]
        base = [a, b, c]
        candidate = [a, b, c, proposed]
        self.assertEqual([], transition.validate_transition(base, candidate))

    def test_final_accepted_transaction_over_chain_is_atomic(self) -> None:
        # From the proposed state above, acceptance retires the accepted chain
        # tail atomically and backlinks it; the chain still terminates.
        a = self.strict_record("EXAMPLE_AUTHORITY_V1")
        b = self.strict_record("EXAMPLE_AUTHORITY_V2", "superseded")
        del b["governed_by"]
        del b["supersedes"]
        b["superseded_by"] = "EXAMPLE_AUTHORITY_V3"
        c = self.strict_record("EXAMPLE_AUTHORITY_V3")
        c["supersedes"] = ["EXAMPLE_AUTHORITY_V2"]
        proposed = self.strict_record("EXAMPLE_AUTHORITY_V4", "proposed")
        proposed["supersedes"] = ["EXAMPLE_AUTHORITY_V3"]
        base = [a, b, c, proposed]
        candidate = [a, b, copy.deepcopy(c), copy.deepcopy(proposed)]
        candidate[2]["status"] = "superseded"
        candidate[2]["superseded_by"] = "EXAMPLE_AUTHORITY_V4"
        candidate[3]["status"] = "accepted"
        self.assertEqual([], transition.validate_transition(base, candidate))

    def test_active_records_still_require_array_fields(self) -> None:
        record = copy.deepcopy(self.candidate[2])
        record["governed_by"] = None
        record["supersedes"] = None
        errors = self.errors(candidate=[record])
        self.assertTrue(any("governed_by is not an array" in error for error in errors))
        self.assertTrue(any("supersedes is not an array" in error for error in errors))

    def test_superseded_record_cannot_newly_activate_edge(self) -> None:
        # A record that was never accepted must not appear as a superseded
        # successor claiming a supersession edge over an accepted authority.
        base = copy.deepcopy(self.base) + [self.strict_record("EXAMPLE_AUTHORITY_V4")]
        late = self.strict_record("EXAMPLE_AUTHORITY_V5", "superseded")
        late["supersedes"] = ["EXAMPLE_AUTHORITY_V4"]
        late["superseded_by"] = "EXAMPLE_AUTHORITY_V6"
        candidate = copy.deepcopy(self.candidate)
        candidate.append(copy.deepcopy(base[2]))
        candidate.append(late)
        errors = transition.validate_transition(base, candidate)
        self.assertTrue(any("cannot carry a new edge" in error for error in errors))
        self.assertTrue(any("creates already-superseded authority" in error for error in errors))
        self.assertTrue(any("nonexistent successor" in error for error in errors))

    def test_cycle_in_supersession_chain_is_rejected(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[0]["superseded_by"] = "AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V1"
        candidate[2]["status"] = "superseded"
        candidate[2]["superseded_by"] = "AGENT_REPO_KNOWLEDGE_GOVERNANCE_V1"
        errors = self.errors(candidate=candidate)
        self.assertTrue(
            any("cycle at" in error for error in errors),
            errors,
        )

    def test_chain_terminating_at_proposed_successor_is_rejected(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[2]["status"] = "proposed"
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("terminates at a proposed successor" in error for error in errors))
        self.assertTrue(any("backlinks non-accepted successor" in error for error in errors))

    def test_mutating_a_frozen_legacy_record_is_rejected(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        candidate[0]["superseded_by"] = "AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V1"
        errors = self.errors(candidate=candidate)
        self.assertTrue(any("mutates historical successor backlink" in error for error in errors))

    def test_forked_current_authority_is_rejected(self) -> None:
        candidate = copy.deepcopy(self.candidate)
        fork = self.strict_record("FORKED_AUTHORITY_V1")
        fork["supersedes"] = ["AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V0"]
        candidate.append(fork)
        errors = self.errors(candidate=candidate)
        self.assertTrue(
            any("superseded by multiple successors" in error for error in errors),
            errors,
        )


if __name__ == "__main__":
    unittest.main()


class HistoricalFormatCorrectionTest(unittest.TestCase):
    """OWNER FORMAT-CORRECTION AUTHORIZATION 2026-11-07 (narrow classification).

    An accepted/superseded record whose supersedes was illegally written as an
    object (violating the array requirement) may be corrected to the legal empty
    array exactly when (a) the spec id is registered via format_correction_specs,
    (b) the old value is a dict, and (c) the new value is precisely []. Every
    other change still fails closed.
    """

    def well_formed(self, spec_id, supersedes):
        return {
            "spec_id": spec_id,
            "status": "accepted",
            "spec_kind": "implementation",
            "authority_level": "governing_spec",
            "implementation_authority": "contracts",
            "scope": ["historical format transition"],
            "governed_by": [],
            "external_authorities": [],
            "supersedes": supersedes,
            "superseded_by": None,
            "owners": ["fixture-owner"],
        }

    def setUp(self) -> None:
        # legacy-form id (non-strict) carrying the illegal object supersedes,
        # mirroring the real TE_V1 shape on main
        self.base = [
            self.well_formed(
                "SOME_TRANSITION_EXCEPTION_V1",
                {"illegal": "object-form", "scope": "everything"},
            ),
            self.well_formed("SOME_OTHER_V1", []),
        ]

    def run_validate(self, candidate, registered=()):
        return transition.validate_transition(
            copy.deepcopy(self.base),
            candidate,
            format_correction_specs=frozenset(registered),
        )

    def candidate_with(self, spec_id, supersedes):
        candidate = copy.deepcopy(self.base)
        for record in candidate:
            if record["spec_id"] == spec_id:
                record["supersedes"] = supersedes
        return candidate

    def has_mutation_error(self, errors, spec_id):
        return any(
            spec_id in e and "mutates accepted supersedes metadata" in e
            for e in errors
        )

    def test_unregistered_correction_still_fails_closed(self):
        candidate = self.candidate_with("SOME_TRANSITION_EXCEPTION_V1", [])
        errors = self.run_validate(candidate, registered=())
        self.assertTrue(
            self.has_mutation_error(errors, "SOME_TRANSITION_EXCEPTION_V1")
        )

    def test_registered_correction_passes(self):
        candidate = self.candidate_with("SOME_TRANSITION_EXCEPTION_V1", [])
        errors = self.run_validate(
            candidate, registered=("SOME_TRANSITION_EXCEPTION_V1",)
        )
        self.assertEqual(errors, [])

    def test_registered_correction_to_nonempty_list_still_fails(self):
        candidate = self.candidate_with(
            "SOME_TRANSITION_EXCEPTION_V1", ["SOME_OTHER_V1"]
        )
        errors = self.run_validate(
            candidate, registered=("SOME_TRANSITION_EXCEPTION_V1",)
        )
        self.assertTrue(
            self.has_mutation_error(errors, "SOME_TRANSITION_EXCEPTION_V1")
        )

    def test_registered_correction_keeps_object_form_still_fails(self):
        candidate = self.candidate_with(
            "SOME_TRANSITION_EXCEPTION_V1", {"illegal": "still-object"}
        )
        errors = self.run_validate(
            candidate, registered=("SOME_TRANSITION_EXCEPTION_V1",)
        )
        self.assertTrue(
            self.has_mutation_error(errors, "SOME_TRANSITION_EXCEPTION_V1")
        )

    def test_registered_id_without_object_base_gets_no_exemption(self):
        candidate = self.candidate_with("SOME_OTHER_V1", ["NEW_V1"])
        errors = self.run_validate(candidate, registered=("SOME_OTHER_V1",))
        self.assertTrue(self.has_mutation_error(errors, "SOME_OTHER_V1"))


class ProposalWithdrawalTest(unittest.TestCase):
    """proposed -> withdrawn is the only exit from a proposal besides acceptance."""

    @staticmethod
    def record(spec_id: str, status: str, **extra):
        item = {
            "spec_id": spec_id,
            "status": status,
            "spec_kind": "implementation",
            "authority_level": "governing_spec",
            "implementation_authority": "contracts",
            "scope": ["a bounded proposal"],
            "governed_by": [],
            "external_authorities": [],
            "supersedes": [],
            "superseded_by": None,
            "owners": ["fixture-owner"],
        }
        item.update(extra)
        return item

    def errors(self, base, candidate):
        return transition.validate_transition(base, candidate)

    def test_status_only_withdrawal_passes(self) -> None:
        base = [self.record("SOME_PROPOSAL_V1", "proposed")]
        candidate = [self.record("SOME_PROPOSAL_V1", "withdrawn")]
        self.assertEqual(self.errors(base, candidate), [])

    def test_withdrawal_compares_exact_json_numbers_from_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base, candidate = Path(tmp) / "base.json", Path(tmp) / "candidate.json"

            def write_record(path, status, number):
                record = self.record("EXAMPLE_V1", status, weight="NUMBER")
                path.write_text(json.dumps([record]).replace('"NUMBER"', number), encoding="utf-8")

            for status in ("proposed", "withdrawn"):
                for before, after, expected in (
                    ("0.1", "0.10000000000000001", 1),
                    ("1e-400", "0", 1),
                    ("1.0", "1", 0),
                ):
                    with self.subTest(status=status, before=before, after=after):
                        write_record(base, status, before)
                        write_record(candidate, "withdrawn", after)
                        result = subprocess.run(
                            [sys.executable, "-B", str(ROOT / ".agents/tools/validate_spec_transition.py"),
                             "--base", str(base), "--candidate", str(candidate)],
                            capture_output=True, text=True, timeout=10,
                        )
                        self.assertEqual(result.returncode, expected, result.stderr)
                        if expected:
                            self.assertIn("mutates weight", result.stderr)

    def test_withdrawal_preserves_json_booleans_at_every_depth(self) -> None:
        # JSON false and 0 (likewise true and 1) are different values, even
        # when Python container equality considers the two records equal.
        for status in ("proposed", "withdrawn"):
            for before, after in (
                (True, 1), (1, True), (False, 0.0), (0, False),
                ({"items": [None, {"flag": False}]}, {"items": [None, {"flag": 0}]}),
                ([{"value": 1.0}], [{"value": True}]),
            ):
                with self.subTest(status=status, before=before, after=after):
                    base = self.record("EXAMPLE_V1", status, extra=before)
                    candidate = dict(copy.deepcopy(base), status="withdrawn")
                    self.assertEqual([], self.errors([base], [candidate]))
                    candidate["extra"] = after
                    errors = self.errors([base], [candidate])
                    self.assertTrue(any("mutates extra" in e for e in errors), errors)

    def test_withdrawal_preserves_json_object_semantics(self) -> None:
        base = self.record("EXAMPLE_V1", "proposed", extra={"a": 1, "b": [True, None]})
        candidate = dict(base, status="withdrawn", extra={"b": [True, None], "a": 1.0})
        self.assertEqual([], self.errors([base], [candidate]))
        candidate["extra"]["b"].reverse()
        self.assertTrue(self.errors([base], [candidate]))

    def test_withdrawal_rejects_any_other_record_change(self) -> None:
        base = [self.record("SOME_PROPOSAL_V1", "proposed")]
        candidate = [self.record("SOME_PROPOSAL_V1", "withdrawn", scope=["widened"])]
        errors = self.errors(base, candidate)
        self.assertIn("SOME_PROPOSAL_V1 mutates authority field while withdrawing: scope", errors)
        candidate = [self.record("SOME_PROPOSAL_V1", "withdrawn", supersedes=["SOME_AUTHORITY_V1"])]
        errors = self.errors(base, candidate)
        self.assertIn("SOME_PROPOSAL_V1 mutates supersedes while withdrawing", errors)
        candidate = [self.record("SOME_PROPOSAL_V1", "withdrawn", superseded_by="SOME_OTHER_V1")]
        errors = self.errors(base, candidate)
        self.assertTrue(any("must be null when withdrawn" in error for error in errors))

    def test_only_proposals_can_be_withdrawn(self) -> None:
        base = [self.record("SOME_AUTHORITY_V1", "accepted")]
        candidate = [self.record("SOME_AUTHORITY_V1", "withdrawn")]
        errors = self.errors(base, candidate)
        self.assertEqual(errors, ["SOME_AUTHORITY_V1 has forbidden lifecycle transition: accepted -> withdrawn"])
        old = self.record("OLD_AUTHORITY_V1", "superseded", superseded_by="SOME_AUTHORITY_V1")
        errors = self.errors([old, base[0]], [self.record("OLD_AUTHORITY_V1", "withdrawn"), base[0]])
        self.assertIn("OLD_AUTHORITY_V1 has forbidden lifecycle transition: superseded -> withdrawn", errors)

    def test_withdrawn_is_terminal_and_immutable(self) -> None:
        withdrawn = self.record("SOME_PROPOSAL_V1", "withdrawn")
        for revived in ("proposed", "accepted"):
            errors = self.errors([withdrawn], [self.record("SOME_PROPOSAL_V1", revived)])
            self.assertIn(f"SOME_PROPOSAL_V1 has forbidden lifecycle transition: withdrawn -> {revived}", errors)
        self.assertEqual(self.errors([withdrawn], [copy.deepcopy(withdrawn)]), [])
        errors = self.errors([withdrawn], [self.record("SOME_PROPOSAL_V1", "withdrawn", scope=["edited"])])
        self.assertIn("SOME_PROPOSAL_V1 mutates accepted authority field: scope", errors)

    def test_withdrawn_records_are_never_created_nor_omitted(self) -> None:
        born = [self.record("SOME_PROPOSAL_V1", "withdrawn")]
        errors = self.errors([], born)
        self.assertIn("candidate creates already-withdrawn authority: SOME_PROPOSAL_V1", errors)
        errors = self.errors(born, [])
        self.assertIn("candidate omits base authority: SOME_PROPOSAL_V1", errors)

    def test_withdrawn_successor_carries_no_active_edge(self) -> None:
        authority = self.record("SOME_AUTHORITY_V1", "accepted")
        base = [authority, self.record("SOME_AUTHORITY_V2", "proposed", supersedes=["SOME_AUTHORITY_V1"])]
        candidate = [authority, self.record("SOME_AUTHORITY_V2", "withdrawn", supersedes=["SOME_AUTHORITY_V1"])]
        self.assertEqual(self.errors(base, candidate), [])
        retired = self.record("SOME_AUTHORITY_V1", "superseded", superseded_by="SOME_AUTHORITY_V2")
        errors = self.errors(base, [retired, candidate[1]])
        self.assertIn("withdrawn successor SOME_AUTHORITY_V2 must not retire SOME_AUTHORITY_V1", errors)
        self.assertIn("SOME_AUTHORITY_V1 backlinks non-accepted successor: SOME_AUTHORITY_V2", errors)

    def test_nothing_is_governed_by_a_withdrawn_spec(self) -> None:
        base = [
            self.record("SOME_PROPOSAL_V1", "proposed"),
            self.record("SOME_AUTHORITY_V1", "accepted", governed_by=["SOME_PROPOSAL_V1"]),
        ]
        candidate = [self.record("SOME_PROPOSAL_V1", "withdrawn"), copy.deepcopy(base[1])]
        errors = self.errors(base, candidate)
        self.assertIn("SOME_AUTHORITY_V1 is governed by a withdrawn Spec: SOME_PROPOSAL_V1", errors)

    def test_unknown_status_is_still_invalid(self) -> None:
        errors = transition.validate_metadata(self.record("SOME_PROPOSAL_V1", "retired"))
        self.assertEqual(errors, ["record.status is invalid"])

    def test_a_withdrawn_successor_leaves_its_target_supersedable(self) -> None:
        # Review finding: a withdrawn successor carries no active edge and imposes
        # nothing on later candidates, so a later successor of the same authority
        # can be proposed and then accepted.
        authority = self.record("SOME_AUTHORITY_V1", "accepted")
        withdrawn = self.record("SOME_PROPOSAL_V1", "withdrawn", supersedes=["SOME_AUTHORITY_V1"])
        base = [authority, withdrawn]
        renewed = self.record("SOME_AUTHORITY_V2", "proposed", supersedes=["SOME_AUTHORITY_V1"])
        self.assertEqual(self.errors(base, [authority, withdrawn, renewed]), [])
        errors = self.errors(base, [authority, withdrawn, renewed, self.record("SOME_AUTHORITY_V3", "proposed", supersedes=["SOME_AUTHORITY_V1"])])
        self.assertIn("SOME_AUTHORITY_V1 is superseded by multiple successors: SOME_AUTHORITY_V2, SOME_AUTHORITY_V3", errors)
        # Acceptance of the later successor retires the authority the withdrawn
        # proposal had named; the withdrawn record is unchanged and imposes nothing.
        retired = self.record("SOME_AUTHORITY_V1", "superseded", superseded_by="SOME_AUTHORITY_V2")
        accepted_renewed = self.record("SOME_AUTHORITY_V2", "accepted", supersedes=["SOME_AUTHORITY_V1"])
        self.assertEqual(self.errors([authority, withdrawn, renewed], [retired, withdrawn, accepted_renewed]), [])
        # The same acceptance one candidate later, with the withdrawn record already
        # in the base, passes too: every later candidate is free to retire it.
        self.assertEqual(self.errors([retired, withdrawn, accepted_renewed], [retired, withdrawn, accepted_renewed]), [])

    def test_a_withdrawn_record_is_frozen_key_by_key(self) -> None:
        withdrawn = self.record("SOME_PROPOSAL_V1", "withdrawn", note="as proposed")
        errors = self.errors([withdrawn], [self.record("SOME_PROPOSAL_V1", "withdrawn", note="edited")])
        self.assertIn("SOME_PROPOSAL_V1 mutates note after withdrawal", errors)
        errors = self.errors([withdrawn], [self.record("SOME_PROPOSAL_V1", "withdrawn", note="as proposed", extra=1)])
        self.assertIn("SOME_PROPOSAL_V1 adds extra after withdrawal", errors)

    def test_withdrawal_adds_or_drops_no_key(self) -> None:
        base = [self.record("SOME_PROPOSAL_V1", "proposed")]
        errors = self.errors(base, [self.record("SOME_PROPOSAL_V1", "withdrawn", withdrawal_reason="moved")])
        self.assertIn("SOME_PROPOSAL_V1 adds withdrawal_reason while withdrawing", errors)
        trimmed = self.record("SOME_PROPOSAL_V1", "withdrawn")
        del trimmed["owners"]
        errors = self.errors(base, [trimmed])
        self.assertIn("SOME_PROPOSAL_V1 drops authority field while withdrawing: owners", errors)

    def test_frontmatter_schema_admits_withdrawn(self) -> None:
        try:
            import jsonschema
        except ImportError:  # pragma: no cover - optional dependency
            self.skipTest("jsonschema is not installed")
        schema = json.loads((ROOT / ".agents/schemas/spec-frontmatter.schema.json").read_text(encoding="utf-8"))
        jsonschema.Draft202012Validator.check_schema(schema)
        record = self.record("SOME_PROPOSAL_V1", "withdrawn")
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(record))
        self.assertEqual([error.message for error in errors], [])
