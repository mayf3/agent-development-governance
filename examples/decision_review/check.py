"""Compile the decision examples and check theorem dependencies with local Lean 4.19.0."""
import argparse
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
                  ``DecisionReview.exposure_append, ``DecisionReview.cannot_unexpose]
  for name in claims do
    let .thmInfo _ ← getConstInfo name | throwError "Expected a theorem at {name}"
    let deps ← collectAxioms name
    for ax in deps do
      unless #[`propext, `Classical.choice, `Quot.sound].contains ax do
        throwError "{name} depends on {ax}"
    logInfo m!"{name} axioms {deps}"
"""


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
        (work / "Audit.lean").write_text(AUDIT, encoding="utf-8")
        print(run(lean, "-DwarningAsError=true", "Audit.lean").decode().strip())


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
