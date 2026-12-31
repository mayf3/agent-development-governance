#!/usr/bin/env python3
"""Compare the baseline checker snapshot and the frozen reader with the Lean JSONL example.

Run only on reviewed commits. No live service, real log, or CLI defaults are used.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = "8decdd6ff53693d69bfc84b23f9dfb632eea9c28"
BASELINE = "tools/governance/check_formal_invariants_binding.py"  # read from history at OLD
READER = "examples/rule-evolution/jsonl_reader.py"
COMPARATOR = ".agents/tools/compare_rule_evolution.py"


def git(repo, *args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=repo, timeout=30)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def oracle(repo, revision, model, tmp):
    def src(path):
        return git(repo, "show", revision + ":" + path)
    env = dict(os.environ, LEAN_PATH=str(tmp))
    env.pop("LEAN_SYSROOT", None)
    (tmp / "lean-toolchain").write_bytes(src("lean-toolchain"))

    def lean(*args):
        return subprocess.check_output(["lean", "-DwarningAsError=true", *args],
                                       cwd=tmp, env=env, timeout=120)

    require(lean("--version").startswith(b"Lean (version 4.19.0,"), "wrong Lean version")
    (tmp / "PrimitiveCore").mkdir()
    for name in ("Abstraction", "RuleEvolution"):
        path = "PrimitiveCore/" + name
        (tmp / (path+".lean")).write_bytes(src("meta/lean/"+path+".lean"))
        lean("-o", path+".olean", path+".lean")
    (tmp / "Jsonl.lean").write_bytes(model)
    lean("-o", "Jsonl.olean", "Jsonl.lean")
    claims = ["fold_iff", "new_iff", "interior_rejected", "complete", "strict", "empty_not_admitted"]
    (tmp / "Audit.lean").write_text("import Jsonl\n" + "".join(
        f"#print axioms Jsonl.{name}\n" for name in claims), encoding="utf-8")
    audit = lean("Audit.lean")
    lines = audit.decode().splitlines()
    require(len(lines) == len(claims), "incomplete axiom audit")
    for name, line in zip(claims, lines):
        prefix = f"'Jsonl.{name}' "
        require(line.startswith(prefix), "missing theorem")
        result = line[len(prefix):]
        if result != "does not depend on any axioms":
            head = "depends on axioms: ["
            require(result.startswith(head) and result.endswith("]")
                    and set(result[len(head):-1].split(", ")) <= {"propext", "Quot.sound", "Classical.choice"},
                    f"unexpected axioms: {line}")
    return lean("--run", "Jsonl.lean"), audit


def corpus():
    for length in range(9):
        for bits in itertools.product("01", repeat=length):
            data = b"".join(b"{}\n" if b == "1" else b"!\n" for b in bits)
            yield "".join(bits) or "-", data, bool(bits) and "0" not in bits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-repo", required=True, type=Path)
    parser.add_argument("--implementation-revision", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rev = args.implementation_revision
    require(git(ROOT, "rev-parse", "HEAD").decode().strip() == rev, "wrong local candidate HEAD")

    def committed(path):
        data = git(ROOT, "show", rev+":"+path)
        require(data == (ROOT / path).read_bytes(), f"dirty source: {path}")
        return data

    committed("examples/rule-evolution/replay.py")
    model = committed("examples/rule-evolution/Jsonl.lean")
    profile = json.loads(committed("examples/rule-evolution/profile.json"))
    comparator = committed(COMPARATOR)
    snapshots = {"baseline": git(ROOT, "show", OLD+":"+BASELINE), "candidate": committed(READER)}
    inputs = list(corpus())
    plan = {"schema": "rule-comparison/v1", "subject": "jsonl-admission",
            "authority": "experiment/nonempty-and-all-valid/v1", "baseline": OLD,
            "candidate": rev, "adapter": rev, "cost_unit": None, "cases": [
                {"id": key, "input_sha256": sha(data), "obligation": "pass" if valid else "block",
                 "effects": [], "max_cost": None} for key, data, valid in inputs]}
    files = {"plan.json": encode(plan)}
    with tempfile.TemporaryDirectory(prefix="rule-replay-") as temp:
        tmp = Path(temp)
        vectors, audit = oracle(args.model_repo, profile["model_revision"], model, tmp)
        files.update({"vectors.tsv": vectors, "axioms.txt": audit})
        expected = vectors.decode().splitlines()
        require(len(expected) == len(inputs) == 511, "missing vectors")
        for side, source in snapshots.items():
            module = tmp / (side+".py")
            module.write_bytes(source)
            function = runpy.run_path(str(module))["check_jsonl_no_banner_corruption"]
            cases = []
            for line, (key, data, valid) in zip(expected, inputs):
                path = tmp / "fixture.jsonl"
                path.write_bytes(data)
                observed = function(path)
                require(path.read_bytes() == data, "input modified")
                label, before, after = line.split("\t")
                require(label == key and before in ("0", "1") and after == str(int(valid)), "mapping drift")
                reference = before if side == "baseline" else after
                require(observed["ok"] is (reference == "1"), f"{side} differs at {key}")
                if side == "candidate":
                    status = "PASS" if valid else ("UNKNOWN" if not data else "FAIL")
                    require(observed["status"] == status and observed["behavior_verified"] is False,
                            f"wrong evidence class at {key}")
                    if valid:
                        require(observed["checked_lines"] == len(key) and observed["sha256"] == sha(data),
                                "incomplete inspection")
                    elif data:
                        require(observed["failed_line"] == key.index("0")+1, "wrong error location")
                cases.append({"id": key, "input_sha256": sha(data), "allow": observed["ok"],
                              "cost": None, "effects": []})
            files[side+".json"] = encode({"schema": "rule-observation/v1", "side": side,
                "plan_sha256": sha(files["plan.json"]), "revision": plan[side], "adapter": rev,
                "cases": cases})
        (tmp / "compare.py").write_bytes(comparator)
        names = ["plan", "baseline", "candidate"]
        report = runpy.run_path(str(tmp / "compare.py"))["compare"](
            *(files[n+".json"] for n in names),
            **{n+"_sha256": sha(files[n+".json"]) for n in names})
        require(report["contract_met"] and report["decision_verdict"] == "strict"
                and len(report["corrected_decisions"]) == 121 and "101" in report["corrected_decisions"],
                "lost improvement witness")
    files["result.json"] = encode(report)
    files["evidence.json"] = encode({"governance": rev, "model": profile["model_revision"],
        "source_sha256": {k: sha(v) for k, v in {**snapshots, "model": model, "comparator": comparator}.items()},
        "files": {name: sha(data) for name, data in files.items()}, "matched_per_side": len(inputs),
        "valid": sum(valid for _, _, valid in inputs), "withheld_empty": 1,
        "repaired_interior": len(report["corrected_decisions"])-1, "product_acceptance": "UNKNOWN"})
    args.output.mkdir(exist_ok=False)
    for name, data in files.items():
        (args.output / name).write_bytes(data)
    print(files["evidence.json"].decode())


if __name__ == "__main__":
    main()
