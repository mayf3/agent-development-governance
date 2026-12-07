#!/usr/bin/env python3
"""Machine validator for Model-Code Conformance receipts (Conformance Pilot v1).

Enforces strict separation between tool observation, fixture expectation, and
governance verdict, compiled specification proposition bindings, non-vacuous
antecedent coverage, Plausible non-proof discipline, side-effect differential
matching, and exact coordinate revision matching (rejecting stale receipts).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ALLOWED_LEAN_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}
POSITIVE_VERDICTS = {"MODEL_PROVEN", "IMPLEMENTATION_CONFORMANT", "VERIFIED"}
ALLOWED_WITNESS_KINDS = {"PARAMETRIZED_INFINITE", "FINITE_EXHAUSTIVE", "BOUNDED_PBT"}
ALLOWED_OBSERVATIONS = {
    "PROVEN",
    "SUCCESS_NO_PROOF",
    "COUNTEREXAMPLE_FOUND",
    "GAVE_UP",
    "DIFFERENTIAL_MATCH",
    "DIFFERENTIAL_MISMATCH",
}
ALLOWED_EXPECTATIONS = {
    "EXPECTED_PASS",
    "EXPECTED_COUNTEREXAMPLE",
    "EXPECTED_VACUOUS",
    "EXPECTED_REJECT",
}
ALLOWED_VERDICTS = {
    "MODEL_PROVEN",
    "IMPLEMENTATION_CONFORMANT",
    "VERIFIED",
    "DRIFTED",
    "UNKNOWN",
    "STALE",
    "INSUFFICIENT_COVERAGE_VACUOUS",
    "NEGATIVE_CONTROL_PASSED",
}


def _nonempty_str(val: Any) -> bool:
    return isinstance(val, str) and bool(val.strip())


def _rev_matches(actual: str, expected: str) -> bool:
    """Match exact revision strings or matching prefix (>= 7 chars) of the same SHA."""
    if actual == expected:
        return True
    shorter, longer = (actual, expected) if len(actual) <= len(expected) else (expected, actual)
    return len(shorter) >= 7 and longer.startswith(shorter)


def validate_conformance_receipt(
    receipt: Any,
    *,
    expected_model_revision: str | None = None,
    expected_implementation_revision: str | None = None,
    expected_spec_revision: str | None = None,
) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(receipt, dict):
        return {
            "valid": False,
            "effective_verdict": "UNKNOWN",
            "errors": ["receipt must be a JSON object"],
        }

    if receipt.get("schema_version") != 1:
        errors.append("schema_version must be 1")

    for field in (
        "pilot_id",
        "spec_revision",
        "model_revision",
        "implementation_revision",
        "mapping_revision",
        "verifier_revision",
    ):
        if not _nonempty_str(receipt.get(field)):
            errors.append(f"missing or empty top-level field: {field}")

    toolchain = receipt.get("toolchain")
    if not isinstance(toolchain, dict):
        errors.append("toolchain must be an object")
    else:
        for tf in ("lean_version", "plausible_commit"):
            if not _nonempty_str(toolchain.get(tf)):
                errors.append(f"toolchain.{tf} must be non-empty")

    # Negative Control D / Evidence Invalidation: check top-level coordinates first.
    stale_errors: list[str] = []
    if expected_model_revision and _nonempty_str(receipt.get("model_revision")):
        if not _rev_matches(receipt["model_revision"], expected_model_revision):
            stale_errors.append(
                f"STALE_COORDINATE: model_revision={receipt['model_revision']!r} != expected {expected_model_revision!r}"
            )
    if expected_implementation_revision and _nonempty_str(receipt.get("implementation_revision")):
        if not _rev_matches(receipt["implementation_revision"], expected_implementation_revision):
            stale_errors.append(
                f"STALE_COORDINATE: implementation_revision={receipt['implementation_revision']!r} != expected {expected_implementation_revision!r}"
            )
    if expected_spec_revision and _nonempty_str(receipt.get("spec_revision")):
        if not _rev_matches(receipt["spec_revision"], expected_spec_revision):
            stale_errors.append(
                f"STALE_COORDINATE: spec_revision={receipt['spec_revision']!r} != expected {expected_spec_revision!r}"
            )
    errors.extend(stale_errors)

    claims = receipt.get("claims")
    if not isinstance(claims, list) or not claims:
        errors.append("claims must be a non-empty array")
        claims = []

    seen_claim_ids: set[str] = set()
    computed_positive_verified = 0
    computed_positive_total = 0
    computed_negative_passed = 0
    has_drifted = False
    has_vacuous = False

    for idx, claim in enumerate(claims):
        prefix = f"claims[{idx}]"
        if not isinstance(claim, dict):
            errors.append(f"{prefix} must be an object")
            continue

        claim_id = claim.get("claim_id")
        if not _nonempty_str(claim_id):
            errors.append(f"{prefix}.claim_id must be non-empty")
            claim_id = prefix
        elif claim_id in seen_claim_ids:
            errors.append(f"duplicate claim_id: {claim_id}")
        seen_claim_ids.add(claim_id)
        prefix = f"claims[{claim_id}]"

        witness_kind = claim.get("witness_kind")
        if witness_kind not in ALLOWED_WITNESS_KINDS:
            errors.append(f"{prefix}.witness_kind invalid: {witness_kind!r}")

        obs = claim.get("tool_observation")
        if obs not in ALLOWED_OBSERVATIONS:
            errors.append(f"{prefix}.tool_observation invalid: {obs!r}")

        exp = claim.get("fixture_expectation")
        if exp not in ALLOWED_EXPECTATIONS:
            errors.append(f"{prefix}.fixture_expectation invalid: {exp!r}")

        verdict = claim.get("governance_verdict")
        if verdict not in ALLOWED_VERDICTS:
            errors.append(f"{prefix}.governance_verdict invalid: {verdict!r}")

        samples_run = claim.get("samples_run")
        antecedent_hits = claim.get("antecedent_hits")
        if not isinstance(samples_run, int) or isinstance(samples_run, bool) or samples_run < 0:
            errors.append(f"{prefix}.samples_run must be int >= 0")
            samples_run = -1
        if not isinstance(antecedent_hits, int) or isinstance(antecedent_hits, bool) or antecedent_hits < 0:
            errors.append(f"{prefix}.antecedent_hits must be int >= 0")
            antecedent_hits = -1

        binding = claim.get("proposition_binding")
        if not isinstance(binding, dict):
            errors.append(f"{prefix}.proposition_binding must be an object")
            binding = {}
        expected_claim = binding.get("expected_claim")
        submitted_theorem = binding.get("submitted_theorem")
        claim_relation = binding.get("claim_relation")
        axioms = binding.get("axioms")
        sorry_free = binding.get("sorry_free")

        side_fx = claim.get("side_effects_compared")
        if not isinstance(side_fx, dict):
            errors.append(f"{prefix}.side_effects_compared must be an object")
            side_fx = {}

        coords = claim.get("coordinates")
        if not isinstance(coords, dict):
            errors.append(f"{prefix}.coordinates must be an object")
            coords = {}
        else:
            cm = coords.get("model_revision")
            ci = coords.get("implementation_revision")
            if expected_model_revision and _nonempty_str(cm) and not _rev_matches(cm, expected_model_revision):
                stale_errors.append(f"STALE_COORDINATE: {prefix}.coordinates.model_revision={cm!r}")
                errors.append(f"STALE_COORDINATE: {prefix}.coordinates.model_revision={cm!r}")
            if expected_implementation_revision and _nonempty_str(ci) and not _rev_matches(ci, expected_implementation_revision):
                stale_errors.append(f"STALE_COORDINATE: {prefix}.coordinates.implementation_revision={ci!r}")
                errors.append(f"STALE_COORDINATE: {prefix}.coordinates.implementation_revision={ci!r}")

        tool_name = str(claim.get("tool_name") or "")

        # --- Gate 1 (Negative Control A): Plausible / PBT / SUCCESS_NO_PROOF cannot claim MODEL_PROVEN ---
        if verdict == "MODEL_PROVEN":
            if "plausible" in tool_name.lower() or witness_kind == "BOUNDED_PBT":
                errors.append(
                    f"INVALID_PROMOTION: {prefix} uses finite/sampling tool {tool_name!r} ({witness_kind}) to claim MODEL_PROVEN"
                )
            if obs != "PROVEN":
                errors.append(
                    f"INVALID_PROMOTION: {prefix} has tool_observation={obs!r} (not PROVEN), cannot claim MODEL_PROVEN"
                )
            if sorry_free is not True:
                errors.append(f"UNSOUND_PROOF: {prefix} claims MODEL_PROVEN without sorry_free=true")
            if not isinstance(axioms, list) or not set(axioms).issubset(ALLOWED_LEAN_AXIOMS) or "sorryAx" in (axioms or []):
                errors.append(f"DISALLOWED_AXIOMS: {prefix}.axioms={axioms!r} exceeds {sorted(ALLOWED_LEAN_AXIOMS)}")

        # --- Gate 2 (Negative Control B): Substituted `True`, `¬P`, or weakened proposition rejected ---
        if verdict in POSITIVE_VERDICTS:
            if claim_relation != "EXACT_MATCH":
                errors.append(
                    f"PROPOSITION_BINDING_MISMATCH: {prefix} has claim_relation={claim_relation!r} with positive verdict {verdict!r}"
                )
            if not _nonempty_str(expected_claim) or not _nonempty_str(submitted_theorem) or submitted_theorem == "NONE":
                errors.append(f"PROPOSITION_BINDING_MISMATCH: {prefix} missing expected_claim or valid submitted_theorem")

        # --- Gate 3 (Negative Control C): Zero antecedent hits or GAVE_UP cannot pass ---
        if verdict in {"IMPLEMENTATION_CONFORMANT", "VERIFIED"}:
            if antecedent_hits <= 0 or samples_run <= 0 or obs == "GAVE_UP":
                errors.append(
                    f"VACUOUS_COVERAGE: {prefix} claims {verdict} with samples_run={samples_run}, antecedent_hits={antecedent_hits}, obs={obs!r}"
                )
            if obs in {"COUNTEREXAMPLE_FOUND", "DIFFERENTIAL_MISMATCH"}:
                errors.append(f"CONTRADICTION: {prefix} claims {verdict} despite tool_observation={obs!r}")
            if side_fx.get("checked") is True and side_fx.get("matched") is not True:
                errors.append(
                    f"SIDE_EFFECT_DRIFT: {prefix} claims {verdict} with side_effects_compared.matched=false"
                )

        if obs == "DIFFERENTIAL_MATCH" and side_fx.get("checked") is not True:
            errors.append(f"MISSING_SIDE_EFFECT_CHECK: {prefix} reported DIFFERENTIAL_MATCH without side_effects_compared.checked=true")
        if obs == "DIFFERENTIAL_MATCH" and side_fx.get("matched") is not True:
            errors.append(f"SIDE_EFFECT_DRIFT: {prefix} reported DIFFERENTIAL_MATCH while side_effects_compared.matched=false")

        if verdict == "DRIFTED" or obs == "DIFFERENTIAL_MISMATCH" and exp == "EXPECTED_PASS":
            has_drifted = True
        if verdict == "INSUFFICIENT_COVERAGE_VACUOUS":
            has_vacuous = True

        # Accounting separating positive expectations vs negative controls
        if exp == "EXPECTED_PASS":
            computed_positive_total += 1
            if verdict in POSITIVE_VERDICTS:
                computed_positive_verified += 1
        else:
            if verdict in {"NEGATIVE_CONTROL_PASSED", "INSUFFICIENT_COVERAGE_VACUOUS"}:
                computed_negative_passed += 1
            elif verdict in POSITIVE_VERDICTS:
                errors.append(
                    f"CONTROL_MISCLASSIFIED: {prefix} has fixture_expectation={exp!r} but claimed {verdict!r}"
                )

    agg = receipt.get("aggregate")
    if not isinstance(agg, dict):
        errors.append("aggregate must be an object")
        agg = {}
    else:
        if agg.get("positive_claims_total") != computed_positive_total:
            errors.append(
                f"aggregate.positive_claims_total={agg.get('positive_claims_total')} != computed {computed_positive_total}"
            )
        if agg.get("positive_claims_verified") != computed_positive_verified:
            errors.append(
                f"aggregate.positive_claims_verified={agg.get('positive_claims_verified')} != computed {computed_positive_verified}"
            )
        if agg.get("negative_controls_passed") != computed_negative_passed:
            errors.append(
                f"aggregate.negative_controls_passed={agg.get('negative_controls_passed')} != computed {computed_negative_passed}"
            )
        agg_verdict = agg.get("verdict")
        if agg_verdict == "VERIFIED":
            if computed_positive_verified == 0 or computed_positive_verified < computed_positive_total:
                errors.append("aggregate.verdict=VERIFIED but not all positive claims are verified")
            if stale_errors:
                errors.append("aggregate.verdict=VERIFIED on stale coordinates")
            if has_drifted:
                errors.append("aggregate.verdict=VERIFIED despite DRIFTED claim")

    if stale_errors:
        effective = "STALE"
    elif has_drifted:
        effective = "DRIFTED"
    elif has_vacuous and computed_positive_verified < computed_positive_total:
        effective = "INSUFFICIENT_COVERAGE_VACUOUS"
    elif not errors and isinstance(agg, dict) and agg.get("verdict") == "VERIFIED":
        effective = "VERIFIED"
    else:
        effective = "UNKNOWN"

    return {
        "valid": len(errors) == 0,
        "effective_verdict": effective,
        "errors": errors,
        "summary": {
            "positive_claims_total": computed_positive_total,
            "positive_claims_verified": computed_positive_verified,
            "negative_controls_passed": computed_negative_passed,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a Model-Code Conformance JSON receipt.")
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--expected-model-rev", default=None)
    parser.add_argument("--expected-impl-rev", default=None)
    parser.add_argument("--expected-spec-rev", default=None)
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.receipt.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"valid": False, "effective_verdict": "UNKNOWN", "errors": [str(exc)]}, indent=2))
        return 2

    res = validate_conformance_receipt(
        data,
        expected_model_revision=args.expected_model_rev,
        expected_implementation_revision=args.expected_impl_rev,
        expected_spec_revision=args.expected_spec_rev,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
