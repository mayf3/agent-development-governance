# Repository quality and privacy review for 2.0.0-rc.10

A reader should be able to complete one documented task, find its owner and
tell which materials can be shared. The working distribution adds a
[guide](../../.agents/protocol/REPOSITORY_QUALITY_V1.md) to the existing Agent
entry, PREFLIGHT, REVIEW and two templates. It keeps the review proportional
to the affected task. A transfer can introduce personal information through
its history even when the last change removes it.

```text
BASE_HEAD = 14c4159fc6e9d75e5301ca3d91649ede0dd2619f
AUTHORITY_ACTION = REUSE
PRIMARY_AUTHORITY = AGENT_REPOSITORY_QUALITY_V1 CTR-RQ-001 through 009 at BASE_HEAD
RELATED_AUTHORITIES = AGENT_REPOSITORY_PRIVACY_V1 CTR-RP-001 through 004 and AGENT_MODEL_GUIDED_DEVELOPMENT_V1 at BASE_HEAD
PLAN_LEVEL = EXEC_PLAN
ASSURANCE_LEVEL = DURABLE
SCOPE = owner-requested source distribution, guide, examples and isolated trials
DONE_WHEN = self-contained entry, usable task and recovery, exact source and consumer checks, reviewed integration
EXPANSION_TRIGGER = incorrect scope, lost local content, misleading evidence or direct use failure
```

## Try it

Use the two [README commands](../../README.md#try-a-repository-review) in
a clean checkout, then run the following from a full clone. The last command
is optional and needs an installed Lean 4.19.0 binary.

```sh
python3 -B -m unittest discover -s tests
python3 -B tools/replay_consumers.py
python3 -IB examples/decision_review/check.py --lean "$LEAN_BIN"
```

The source maintains the scripts, guide, manifest and installer. Installed
tools depend on local Git and Python. They do not depend on this record,
the source Specs or another checkout. Consumers retain their own entry
points, configuration, approval and release decisions.

## What was checked

On 2026-12-12 the source and authorized code trials used commit
`365c52137f36442d1dc095191b956292ed6ed24a`, manifest SHA-256
`614e14af9a7d6de5a89c27f674ade786c2162d2478fd0d181fbfdf911c5babd2`,
Git 2.50.1 and Python 3.14. The receiving code revision and raw results
remain in the restricted delivery record. Only synthetic material was
used to exercise failures.

- **Source.** The README led to the selected Git commit, the README itself
  and a current manifest. Changing one guide byte failed verification.
  Restoring it passed. At `9dcd0c49a5932e44e2801317b6281bdc6a168d25`
  CONTRIBUTING called bootstrap proposed while README called it superseded.
  The current entry and contribution instructions agree. The earlier
  decision record now identifies its version.
- **Code trial.** In a fresh clone, run the documented command to look up
  one capability and expect its exact ID. Preview wrote nothing. Installing
  all 32 listed files preserved the local Agent entry. Source bytes matched
  and a proposed lock failed the accepted check. The query still succeeded.
  Changing only the ID in the instructions to a nonexistent one failed the
  task with identical directory counts and a matching source lock. Repair
  restored the result. Reverting the installation restored the original Git
  tree and the query worked again. No real consumer accepted an upgrade in
  these trials.
- **Adoption.** An isolated local commit can record a fixture owner's
  acceptance for the same payload. Substituting the source commit fails
  comparison against the independently read manifest and pin. Changing a
  managed file fails local verification. Neither check establishes who had
  authority or whether a real target branch received the change.
- **Scope and recovery.** In a nested uninitialized directory Git found a
  parent repository. Both tools now refuse the input before reading any
  revision. Use a checkout root. A new distribution path that would replace
  differing unmanaged content stops the plan before any write, including
  with the dirty-file override. Reconcile ownership first. Preserve local
  permission bits on managed tool upgrades. Revert an installed change
  through the consumer's normal review and compare the restored tree and
  prior lock.

## Decision checks

These are judgments on bounded examples. Count thresholds, filenames,
successful builds and upstream websites cannot grant permissions.

| Trial | Outcome and scope |
|---|---|
| Private fix or routine public edit with old unrelated documentation | Check affected paths. A broken instruction needed for this task still blocks that claim. Unrelated history can remain outstanding. |
| Remove the only way to find usage, dependencies, support, status, feedback, license or confirmation of success | The reader cannot establish the missing fact. Restore its source or direct link. Treat an unreachable remote target as unverified. Reject obsolete options and proposals presented as live behavior. |
| Small tool and multiple modules | A short usage example can suffice. A second module claiming to own the same state contradicts the declared boundary even in a shallow directory. Retain one owner or clarify the interface before proceeding. |
| First public source package or a demo with downloadable artifacts | Review the whole newly exposed material. Missing rights, an invented reporting channel, an unchecked attachment or an artifact from another revision leaves the affected release unready. No new license, channel or release was created. |
| Referenced site changes or disappears | The dated mapping in the guide and adopted local terms still govern. No new criterion or certification follows. |
| Private and public examples | Use synthetic roles. Preserve required public attribution. Two individually common fields can identify one subject together. Exclude such private combinations in either destination, even with no pattern hit. |
| Suspect material, restricted evidence or prior exposure | Stop the affected transfer. Rebuild from reviewed inputs and check the replacement separately. A previous ref can still carry the item. Retain only a category and safe coordinates. Use the authorized incident path for prior exposure. |
| Authorized urgent containment | Bind owner, incident and effect. Reconcile affected documentation after containment. A permanent fix still needs ordinary change review. |

## What the proof covers

[Review.lean](../../examples/decision_review/Review.lean) extends the
[seven earlier claims](DECISION_REVIEW.md) with three more. A revision
has a resulting tree and a supplied mark for one specified item.
`endpoints_insufficient` exhibits histories of equal length with equal
endpoints and different exposure. `exposure_append` proves the disjunction
law for consecutive lists. `cannot_unexpose` preserves a positive finding
under extension. The [checker](../../examples/decision_review/check.py)
compiles all ten names and checks transitive axiom dependencies against
`propext`, `Classical.choice` and `Quot.sound`.

This model assumes correct marks and complete enumeration. It neither
classifies personal information nor proves a Git traversal correct.
[Transfer tests](../../tests/test_repository_transfer.py) use real local
commits including a deletion, a side branch, a merge result and an
independent replacement. A human still reviews actual recipients, private
context, uninspected materials and publication rights. The trials establish
no production adoption, measured reduction in reader effort or business
outcome.
