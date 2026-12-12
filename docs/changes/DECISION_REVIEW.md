# A portable review of decisions and distribution changes

This record describes rc.9 and its seven declarations. See the
[rc.10 review](REPOSITORY_QUALITY.md) for the current audit and three
additional claims about history.

The repository owner requested a reviewable governance update covering Agent
tools, human choices and joint decisions. The implementation scope here is
local source, examples and isolated tests. Publication, adoption, approval,
changes to other repositories and production operations are separate decisions.

```text
SPEC_GOVERNANCE_MODE = PREFLIGHT
TARGET_REPOSITORY = mayf3/agent-development-governance
ISOLATED_REF = codex/governance-reviewable-20261212
BASE_HEAD = ad0f3ab658755496fb425c1f0878ad15a693e5a5
CURRENT_BASE_HEAD = ad0f3ab658755496fb425c1f0878ad15a693e5a5
ROUTE_STAGE = IMPLEMENTATION
GOAL_OR_TARGET = give users verifiable decision examples and test the actual installed distribution
CURRENT_GAP = an old workflow reference in new indexes and a loss of ordinary permissions during tool replacement
AUTHORITY_ACTION = REUSE
PRIMARY_AUTHORITY = AGENT_MODEL_GUIDED_DEVELOPMENT_V1@ad0f3ab658755496fb425c1f0878ad15a693e5a5 (CTR-MGD-001 through 010)
RELATED_AUTHORITIES = AGENT_DEVELOPMENT_GOVERNANCE_V1 at the same base (CTR-GOV1-001 through 009, 012, 014 through 017 and 020)
AUTHORITY_ACCEPTED_IN_BASE = YES
IMPLEMENTATION_AUTHORITY = contracts
PLAN_LEVEL = EXEC_PLAN
ASSURANCE_LEVEL = DURABLE
EXECUTION_MANDATE = VALID
MUTATION_AUTHORIZATION = VALID
ISOLATED_WRITE_SURFACE = YES
SPEC_GAP_DEPENDENCY = NONE
IMPLEMENTATION_ALLOWED = YES
OPERATION_ALLOWED = NO
EVIDENCE_NEEDED = installed instructions, before and after permissions, manifest, isolated replay, Lean checks and independent review
DONE_WHEN = candidate checks and bounded counterexamples are reproducible without any consumer repository
EXPANSION_TRIGGER = changed accepted meaning, affected base change, incorrect observation or a failed required check
```

## Plan and observable properties

1. Install the candidate in a fresh directory. Follow the new index to the
   active V1 workflow. A V0 format identifier still describes the format.
   Keep existing consumer-owned indexes byte-for-byte during replacement.
   A prepared lock remains proposed until the consumer accepts it.
2. Start the baseline and candidate from the same synthetic input tree.
   Replace a script with the Git executable bit set. Compare bytes and
   permissions separately, then revert and compare the input and final trees.
   A failed or interrupted setup gives no verdict on candidate behavior.
   The installer preserves ordinary POSIX mode bits on existing Python tools.
   New files keep their defaults and special bits never transfer to new code.
3. Check the ordered Git parents and reconstructed tree independently of
   the manifest comparison. A byte-identical script may lose its executable
   flag or gain it. Restore the flag and expect an empty comparison.
   The checks cover listed, regular Git blobs. Host permissions, the invoked
   interpreter and actual launch require separate evidence.
4. Compare seven local propositions to the decision examples below. Keep
   the model, the tested implementation and real user outcomes separate.
   Send the exact commit and test results for independent review. Revert the
   source change as a unit if necessary. Existing release tags, user files and
   consumer pins remain untouched.

## Three decisions and their limits

The [standalone examples](../../examples/decision_review/Review.lean) use
only Lean's standard library. The assumptions below define the scope of
these examples. A project applying them should check its own observations,
policies and costs against the model.

| Decision | Conditional result | Counterexample and recovery |
|---|---|---|
| Tool observation | `digest_insufficient` and `observed_modes` show that a byte digest alone cannot determine whether two regular files have equal Git executable flags. Two accurate flags suffice for this comparison. | Keep the bytes fixed, flip one flag and restore it. Test the real entrypoint separately if launch matters. Missing observations stay unknown. |
| Optional clarification | `optional_threshold` and `optional_cases` use two permitted layouts, two equally weighted preferences, six units for matching and one completely revealing answer. Strict benefit holds for costs below three. | Compare costs two, three and four. A default can explain the same click as a preference. Vary the default on held-out tasks and measure time and missed findings before inferring benefit. |
| Joint choice | `prompt_iff` and `rework` concern an outstanding decision reserved to a person. The local routing policy checks whose turn it is, whether materials are ready and whether they are current. | A returned or stale item waits. Restored inputs allow a request again. `quiet_period` adds an independent condition that can still prevent interruption. A request grants no permission to perform the effect. |

Run with a locally installed Lean 4.19.0 executable. The check imports the
compiled example, resolves the seven fully qualified theorem names and
rejects dependencies outside `propext`, `Classical.choice` and `Quot.sound`.

```sh
python3 -IB examples/decision_review/check.py --lean "$LEAN_BIN"
python3 -B tools/build_manifest.py --check
python3 -B -m unittest discover -s tests
python3 -B tools/replay_consumers.py
```

See [replay instructions](../guides/DELIVERY_REPLAY.md) for the exact input
conditions and [installed guidance](../../.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md#reasoning-about-a-decision)
for application in a project. These proofs concern the local models. Code
tests do not prove full refinement. No production behavior, preference,
review time, interruption rate or consumer adoption is inferred.
