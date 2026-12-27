#!/usr/bin/env python3
"""Check the shipped classifier against a separately pinned Lean table and proof receipt.

No upstream code is executed. Only the decision projection is compared here.
Caller supplies trusted revisions and receipt digest outside the candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".agents/tools"
FIXTURE = ROOT / "examples/rule-evolution"
PROFILE = FIXTURE / "profile.json"
IMPL = TOOLS / "compare_rule_evolution.py"
CLAIM = "rule-evolution.fold-exact"
SCOPE = "rule-table/v1: initial, all 32x16 next states and 32 outputs"
EFFECTS = ["initial_summary", "next_summary", "decision_verdict", "decision_obligations_met"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_table(data, profile, impl):
    """Compare actual call results, including otherwise unreachable summaries."""
    require(sha(data) == profile["table_sha256"], "untrusted or stale model table")
    table = json.loads(data, object_pairs_hook=impl["unique"])
    require(table["schema"] == "rule-table/v1" and table["model_revision"] == profile["model_revision"]
            and table["toolchain"] == "leanprover/lean4:v4.19.0", "model binding mismatch")
    require(table["state_bits_msb"] == ["blockedCase", "served", "violation", "gain", "debt"]
            and table["row_bits_msb"] == ["mustPass", "mustBlock", "old", "new"], "bit order mismatch")
    states = [impl["Summary"](*b) for b in itertools.product([False, True], repeat=5)]
    inputs = [impl["Row"](*b) for b in itertools.product([False, True], repeat=4)]
    steps, results = table["advance"], table["finish"]
    require(len(steps) == len(results) == 32 and all(len(row) == 16 for row in steps),
            "incomplete finite state table")
    require(type(table["initial"]) is int and table["initial"] == 0
            and impl["Summary"]() == states[0], "initial state mismatch")
    for i, state in enumerate(states):
        for j, row in enumerate(inputs):
            k = steps[i][j]
            result = impl["advance"](state, row)
            require(type(k) is int and 0 <= k < 32 and result == states[k]
                    and all(type(bit) is bool for bit in result), f"transition mismatch at {i}/{j}")
        outcome = impl["finish"](state)
        require(list(outcome) == results[i] and type(outcome[1]) is bool
                and type(results[i][1]) is bool, f"finish mismatch at {i}")
    # Separately challenge the Python traversal. A correct transition function
    # would not detect a driver dropping a row or reversing boolean fields.
    count = 0
    for size in range(5):
        for sequence in itertools.product(range(16), repeat=size):
            k = table["initial"]
            for j in sequence:
                k = steps[k][j]
            observed = impl["classify"]([inputs[j] for j in sequence])
            require(list(observed) == results[k] and type(observed[1]) is bool,
                    f"fold mismatch for {sequence}")
            count += 1
    return {"initial": 1, "transitions": 512, "outputs": 32, "lists_length_0_to_4": count}


def check_projection(table, compare):
    """Exercise the whole bytes -> decision path on the public input alphabet.

    Rows 12..15 assert both labels. Only the model API admits such input.
    Repetition refers to the same boolean shape on DISTINCT concrete inputs.
    """
    n = 0
    for length in range(1, 5):
        for word in itertools.product(range(12), repeat=length):
            step = table["initial"]
            plan = {"schema": "rule-comparison/v1", "subject": "projection", "authority": "frozen",
                    "baseline": "a"*40, "candidate": "b"*40, "adapter": "c"*40,
                    "cases": [], "cost_unit": None}
            observations = {"baseline": [], "candidate": []}
            for pos, digit in enumerate(word):
                step = table["advance"][step][digit]
                key = {"id": str(pos), "input_sha256": sha(f"{pos}/{digit}".encode()), "effects": []}
                plan["cases"].append({**key, "obligation": ("preserve", "block", "pass")[digit >> 2],
                                      "max_cost": None})
                for side, bit in (("baseline", 2), ("candidate", 1)):
                    observations[side].append({**key, "allow": bool(digit & bit), "cost": None})
            inputs = [json.dumps(plan).encode()]
            for side in observations:
                inputs.append(json.dumps({"schema": "rule-observation/v1", "side": side,
                                          "plan_sha256": sha(inputs[0]), "revision": plan[side],
                                          "adapter": plan["adapter"], "cases": observations[side]}).encode())
            report = compare(*inputs, plan_sha256=sha(inputs[0]), baseline_sha256=sha(inputs[1]),
                             candidate_sha256=sha(inputs[2]))
            verdict, full = table["finish"][step]
            require(report["decision_verdict"] == verdict
                    and report["decision_obligations_met"] is full and report["contract_met"] is full,
                    f"observation projection mismatch for {word}")
            n += 1
    return n


def bind_kernel(data, digest, profile):
    gate = runpy.run_path(str(TOOLS / "validate_verification_evidence.py"))
    frozen = profile["claims"]
    gate["admit"](data, profile["model_revision"], digest, required_proofs=tuple(frozen))
    checks = json.loads(data)["checks"]
    index = {(c["claimId"], c["evidenceClass"]): c for c in checks}
    for key, claim in frozen.items():
        proof = index[key, "KERNEL_PROOF"]["details"]
        require(proof["theorem"] == claim["theorem"] and
                proof.get("claimSha256") == sha(claim["proposition"].encode()), f"wrong theorem: {key}")
        for suffix in (".wrong-type", ".wrong-polarity"):
            control = index.get((key + suffix, "NEGATIVE_CONTROL"))
            require(control and control["subjectOutcome"] == "EXPECTED_REJECTION"
                    and control["details"].get("diagnostic") == "type mismatch",
                    f"missing substitution control: {key}{suffix}")
    return index[CLAIM, "KERNEL_PROOF"]["details"]


def receipts(profile, proof, revision, counts):
    model = profile["model_revision"]
    expected = profile["claims"][CLAIM]["proposition"]
    coords = {"model_revision": model, "implementation_revision": revision}
    adapter = "governance.rule-evolution.v1"
    detail = {
        "adapterKind": "IMPLEMENTATION", "adapterId": adapter, "modelRevision": model,
        "implementationRevision": revision, "mappingRevision": revision,
        "claimSha256": sha(expected.encode()), "scope": SCOPE, "witnessKind": "FINITE_EXHAUSTIVE",
        "criticalEffects": EFFECTS, "criticalEffectsMatched": True,
        "samplesTried": 545, "premiseSatisfied": 545, "coverage": counts,
        "tableSha256": profile["table_sha256"], "implementationSha256": sha(IMPL.read_bytes()),
    }
    lower = {"schemaVersion": "verification-evidence/v1",
             "producer": {"repo": "mayf3/agent-development-governance", "revision": revision},
             "checks": [{"claimId": CLAIM, "evidenceClass": "DIFFERENTIAL_TEST",
                         "subjectOutcome": "NO_COUNTEREXAMPLE_WITHIN_BOUND",
                         "expectedOutcome": "NO_COUNTEREXAMPLE_WITHIN_BOUND",
                         "gateVerdict": "PASS", "details": detail}]}
    common = {"claim_id": CLAIM, "pilot": "rule-evolution", "fixture_expectation": "EXPECTED_PASS",
              "coordinates": coords}
    binding = {"expected_claim": expected, "submitted_theorem": proof["theorem"],
               "claim_relation": "EXACT_MATCH", "axioms": proof["axioms"], "sorry_free": True}
    claims = [
        {**common, "tool_name": "Lean 4.19.0", "witness_kind": "PARAMETRIZED_INFINITE",
         "proposition_binding": binding, "samples_run": 1, "antecedent_hits": 1,
         "tool_observation": "PROVEN", "governance_verdict": "MODEL_PROVEN",
         "side_effects_compared": {"checked": False, "matched": False}},
        {**common, "tool_name": adapter, "witness_kind": "FINITE_EXHAUSTIVE", "scope": SCOPE,
         "proposition_binding": {**binding, "submitted_theorem": "NONE",
                                 "claim_relation": "NOT_APPLICABLE", "axioms": [], "sorry_free": False},
         "samples_run": 545, "antecedent_hits": 545, "tool_observation": "DIFFERENTIAL_MATCH",
         "governance_verdict": "IMPLEMENTATION_CONFORMANT",
         "side_effects_compared": {"checked": True, "matched": True, "effects": EFFECTS}},
    ]
    aggregate = {"schema_version": 1, "pilot_id": "rule-evolution", **coords,
                 "spec_revision": profile["spec_revision"],
                 "mapping_revision": revision, "verifier_revision": revision,
                 "toolchain": {"lean_version": "4.19.0", "plausible_commit": "not-used"},
                 "claims": claims, "aggregate": {"positive_claims_total": 2, "positive_claims_verified": 2,
                                                 "negative_controls_passed": 0, "verdict": "VERIFIED"}}
    return encode(lower), aggregate


def pinned(revision):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, timeout=30)
    require(git("rev-parse", "HEAD").decode().strip() == revision, "wrong implementation revision")
    for file in (Path(__file__).resolve(), PROFILE, IMPL, TOOLS / "validate_conformance_record.py",
                 TOOLS / "validate_verification_evidence.py"):
        require(git("show", revision + ":" + file.relative_to(ROOT).as_posix()) == file.read_bytes(),
                f"uncommitted verifier input: {file.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation-revision", required=True)
    parser.add_argument("--model-revision", required=True)
    parser.add_argument("--table", type=Path, required=True)
    parser.add_argument("--table-sha256", required=True, help="from independent export of model revision")
    parser.add_argument("--spec-revision", required=True)
    parser.add_argument("--profile-sha256", required=True, help="independently reviewed model claims")
    parser.add_argument("--kernel-receipt", type=Path, required=True)
    parser.add_argument("--kernel-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True, help="a fresh evidence directory")
    args = parser.parse_args()
    rev = args.implementation_revision
    pinned(rev)
    frozen = PROFILE.read_bytes()
    require(sha(frozen) == args.profile_sha256, "unexpected claim profile")
    profile = json.loads(frozen)
    require(args.model_revision == profile["model_revision"], "unexpected model revision")
    require(args.spec_revision == profile["spec_revision"], "unexpected rule contract")
    require(args.table_sha256 == profile["table_sha256"], "independent table digest mismatch")
    kernel = args.kernel_receipt.read_bytes()
    proof = bind_kernel(kernel, args.kernel_sha256, profile)
    data = args.table.read_bytes()
    impl = runpy.run_path(str(IMPL))
    counts = check_table(data, profile, impl)
    counts["json_decision_words_1_to_4"] = check_projection(json.loads(data), impl["compare"])
    adapter, report = receipts(profile, proof, rev, counts)
    validate = runpy.run_path(str(TOOLS / "validate_conformance_record.py"))["validate_conformance_receipt"]
    checked = validate(
        report, expected_model_revision=args.model_revision, expected_implementation_revision=rev,
        expected_mapping_revision=rev, expected_verifier_revision=rev,
        expected_spec_revision=profile["spec_revision"], kernel_receipt=kernel,
        kernel_receipt_sha256=args.kernel_sha256, adapter_receipt=adapter,
        adapter_receipt_sha256=sha(adapter), adapter_producer="mayf3/agent-development-governance",
        adapter_revision=rev, required_model_proofs=(CLAIM,), required_differential=(CLAIM,),
        expected_claim_sha256={CLAIM: sha(profile["claims"][CLAIM]["proposition"].encode())})
    require(checked["valid"] and checked["effective_verdict"] == "VERIFIED", str(checked))
    pinned(rev)
    args.output.mkdir(exist_ok=False)
    for name, data in [("adapter", adapter), ("conformance", encode(report)), ("check", encode(checked))]:
        (args.output / (name + ".json")).write_bytes(data)
    print(json.dumps({"scope": SCOPE, "compared": counts, "adapter_sha256": sha(adapter),
                      "conformance_sha256": sha(encode(report)), "product_acceptance": "UNKNOWN"}))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, OSError, TypeError, subprocess.SubprocessError) as error:
        print(f"rule comparison evidence not verified: {error}", file=sys.stderr)
        sys.exit(1)
