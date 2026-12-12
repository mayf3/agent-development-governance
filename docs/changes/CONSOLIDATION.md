# Consolidation review for 2.0.0-rc.11

An owner wants to reduce duplicate maintenance without breaking an existing
entrypoint. A merged pull request and one successful request leave two
questions open. Does the branch still point to the delivered work? Can the
old writer return on restart or retry? The [guide](../../.agents/protocol/REPOSITORY_QUALITY_V1.md#合仓前先试一条业务路径)
puts those questions on the existing review path for affected changes.

```text
BASE_HEAD = aafdde2238766c3dc7964ed6d111deaba1bdc8a5
AUTHORITY_ACTION = REUSE
PRIMARY_AUTHORITY = AGENT_REPOSITORY_QUALITY_V1 CTR-RQ-002, 004, 008, 009 at BASE_HEAD
RELATED_AUTHORITIES = AGENT_MODEL_CONVERGENCE_V1 CTR-CONV-002 through 007, AGENT_REPOSITORY_PRIVACY_V1 and AGENT_MODEL_GUIDED_DEVELOPMENT_V1 at BASE_HEAD
PLAN_LEVEL = EXEC_PLAN
ASSURANCE_LEVEL = DURABLE
SCOPE = working distribution, source examples and isolated trials
DONE_WHEN = installed instructions work, paired cases distinguish the outcomes, source and consumer checks reviewed
EXPANSION_TRIGGER = reader task fails, evidence is ambiguous, privacy or support boundary changes
```

## Reproduce the distinction

In a full source clone follow the [review commands](../../README.md#try-a-repository-review)
and run the following checks. The last command is optional and uses a local
Lean 4.19.0 binary.

```sh
python3 -B -m unittest discover -s tests
python3 -B tools/replay_consumers.py
python3 -IB examples/decision_review/check.py --lean "$LEAN_BIN"
```

- **Git.** The [installed entry test](../../tests/test_agent_entrypoints.py)
  delivers a commit and reverts its behavior. The delivery stays reachable.
  Reusing the topic name with a sibling commit gives identical final trees
  and a different ancestry answer. An unresolved revision raises a separate
  error. The command cannot establish that the functionality is in use.
- **Model.** In [Review.lean](../../examples/decision_review/Review.lean),
  `fresh_path_insufficient` gives two counterexamples. `retirement_iff`
  characterizes absence of attempts to the old writer on all finite traces.
  Submission uses the live target, restart reloads the saved target and
  retry uses the queued target. These are the only actions. Saved and
  queued targets stay fixed. Every one of the three probes is reachable.
- **Implementation check.** The [runner](../../examples/decision_review/check.py)
  records attempts in a temporary directory. It checks all eight settings
  against the three probes and one mixed trace each. Lean checks each
  observed Boolean against the function and audits the named theorems.
  A system with another route needs separate evidence. This model makes
  no claim about successful delivery, deduplication or real deployments.

For a consumer trial, first run a documented lookup from a clean copy.
Preview and apply the exact distribution, check the original entry and
lookup, and verify that a proposed lock does not confer acceptance. Change
only the example lookup to an unknown ID and expect the reader task to fail.
Restore it, reverse the preparation and check the initial tree and result.
Record the revisions, observations and limits with the delivery. Keep raw
consumer material local. Consumers retain their own pins. The owner decides
whether to end support or authorize a freeze. No operation follows from
this example.
