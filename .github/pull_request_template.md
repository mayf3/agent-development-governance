## Route

```text
GOAL_OR_TARGET =
CURRENT_GAP =
AUTHORITY_ACTION = REUSE | AMEND | SUPERSEDE | NEW |
                   AMEND_OR_NEW_PENDING_OWNERSHIP
PRIMARY_AUTHORITY =
AUTHORITY_REVISION =
ROUTE_STAGE = AUTHORITY_AUTHORING | IMPLEMENTATION | OPERATION
AUTHORITY_ACCEPTED_IN_BASE = YES | NO | NOT_APPLICABLE
ATOMIC_SPEC_IMPLEMENTATION_PERMITTED = YES | NO
SCOPE_CHECK =
BOUNDARY_CHECK =
PLAN_LEVEL = NONE | BRIEF | EXEC_PLAN
ASSURANCE_LEVEL = ROUTINE | DURABLE | CONTROLLED
EXECUTION_MANDATE = VALID | INVALID | NOT_APPLICABLE
SPEC_GAP_DEPENDENCY = NONE | NON_LOAD_BEARING | LOAD_BEARING
LIVE_AUTHORITY_GAP = NONE | DETECTED
```

For an amendment, assess the new rule in the base, even if its parent
is already accepted. Resolve any live authority gap docs first and link
the scoped Owner disposition. Do not assert atomic permission by default.

## Scope and non-goals

Describe the bounded change, allowed/forbidden effects, implementation choices that are not Contracts, and exclusions.

## Evidence and stop

```text
EVIDENCE_NEEDED =
DONE_WHEN =
EXPANSION_TRIGGER =
NEXT_REAL_ACTION =
```

## Validation / conformance

```text
REVIEW_SCOPE = AFFECTED | FULL
IMPLEMENTATION_STATE =
VERIFICATION_STATE =
CONFORMANCE_RESULT =
IMPLEMENTATION_READY_TO_MERGE =
```

Link executed Observations and qualified Evidence. Identify skipped or unknown
checks. For changed Agent instructions, show a failing example and its replay
where available. If the evaluator changed too, explain what independently
establishes the expected result.

## Review / acceptance binding

The conformance scope above selects Contracts. The route field below selects
the review needed for this Head. For example, a receipt-only Head change can
use `DELTA` with `AFFECTED` conformance. Recheck the final Head.

```text
review.scope = NONE | DELTA | FULL
review.scope_reason =
review.impact_evidence =
review.full_review_basis = INITIAL_REVIEW | ACCEPTED_FULL_GATE | UNBOUNDED_IMPACT  (FULL only)
REVIEW_TARGET_HEAD =
BASE_HEAD =
CURRENT_BASE_HEAD =
REVIEWER_ID =
SCOPE_REVIEW =
REVIEWED_BASE_COMMIT =
REVIEWED_SPEC_COMMIT =
FINAL_ACCEPTED_HEAD = <authority acceptance only>
ACCEPTANCE_ACTOR =
ACCEPTED_AT =
FINAL_HEAD_RECHECK =
SEMANTIC_DELTA_AFTER_REVIEW =
```

## Explicit non-effects

State consumer, runtime, production, permission, Secret, deployment, migration, and GitHub-setting effects that did not occur.
