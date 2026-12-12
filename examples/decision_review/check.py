"""Compile the decision examples and check theorem dependencies with local Lean 4.19.0."""
import argparse
from itertools import product
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent

# Import the actual names from the compiled example. Missing or renamed
# theorems fail elaboration. Check their transitive logical dependencies.
AUDIT = """
import Lean
import Review
open Lean in
run_cmd do
  let claims := #[``DecisionReview.digest_insufficient, ``DecisionReview.observed_modes,
                  ``DecisionReview.optional_threshold, ``DecisionReview.optional_cases,
                  ``DecisionReview.prompt_iff, ``DecisionReview.rework,
                  ``DecisionReview.quiet_period, ``DecisionReview.endpoints_insufficient,
                  ``DecisionReview.exposure_append, ``DecisionReview.cannot_unexpose,
                  ``DecisionReview.fresh_path_insufficient, ``DecisionReview.retirement_iff]
  for name in claims do
    let .thmInfo _ ← getConstInfo name | throwError "Expected a theorem at {name}"
    let deps ← collectAxioms name
    for ax in deps do
      unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
        throwError "{name} depends on {ax}"
    logInfo m!"{name} axioms {deps}"
"""


def probe_examples(work):
    """Compare attempts by a file-backed toy client with the Lean definitions."""
    probes = (("submit",), ("restart", "submit"), ("retry",),
              ("submit", "restart", "retry", "submit"))
    saved = work / "settings"
    queued = work / "pending"
    attempts = work / "attempts"
    examples = []
    for initial, persisted, pending in product(("current", "retired"), repeat=3):
        saved.write_text(persisted, encoding="ascii")
        queued.write_text(pending, encoding="ascii")
        targets = ", ".join(str(v == "retired").lower() for v in (initial, persisted, pending))
        for trace in probes:
            live = initial
            with attempts.open("w", encoding="ascii") as log:
                for step in trace:
                    if step == "restart":
                        live = saved.read_text(encoding="ascii")
                    elif step == "retry":
                        print(queued.read_text(encoding="ascii"), file=log)
                    elif step == "submit":
                        print(live, file=log)
                    else:
                        raise ValueError(step)
            rows = attempts.read_text(encoding="ascii").splitlines()
            if len(rows) != len(trace) - trace.count("restart"):
                raise ValueError("missing write observation")
            observed = str("retired" in rows).lower()
            steps = ", ".join("." + v for v in trace)
            examples.append(f"example : attemptsOld ⟨{targets}⟩ [{steps}] = {observed} := by decide")
    return examples


def check(lean):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        env = {"HOME": temp, "TMPDIR": temp, "LEAN_PATH": temp, "PATH": os.defpath}

        def run(*args):
            return subprocess.check_output(args, cwd=work, env=env,
                                           stderr=subprocess.STDOUT, timeout=90)

        version = run(lean, "--version").decode().strip()
        if not version.startswith("Lean (version 4.19.0,"):
            raise ValueError(f"Expected Lean 4.19.0, found {version}")
        print(version, flush=True)
        (work / "Review.lean").write_bytes((HERE / "Review.lean").read_bytes())
        run(lean, "-DwarningAsError=true", "-o", "Review.olean", "Review.lean")
        examples = probe_examples(work)
        extra = "\nopen DecisionReview\n" + "\n".join(examples) + "\n"
        (work / "Audit.lean").write_text(AUDIT + extra, encoding="utf-8")
        print(run(lean, "-DwarningAsError=true", "Audit.lean").decode().strip())
        print(len(examples), "fixture traces agreed with the model")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, required=True, help="Installed Lean 4.19.0 binary")
    args = parser.parse_args()
    try:
        check(args.lean.absolute())
    except subprocess.CalledProcessError as exc:
        parser.exit(1, exc.output.decode(errors="replace") + "\n")
    except (OSError, subprocess.TimeoutExpired, ValueError) as exc:
        parser.exit(1, f"check failed, {exc}\n")
