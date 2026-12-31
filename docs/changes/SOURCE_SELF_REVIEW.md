# Source review and correction, 2026-12-31

The owner requested correction and independent verification of the source
repository only. No consumer rollout, release, history rewrite or adoption.
This record accompanies the exact review and integration receipts in the PRs.

## Current confirmation of the withdrawal rule

[#53](https://github.com/mayf3/agent-development-governance/pull/53)
recorded AMEND with AUTHORITY_ACCEPTED_IN_BASE set to YES. The parent
authority existed, but the requested addition did not. The correct value
for that addition was NO. The change also recorded a live authority gap
and introduced the rule and implementation together. CTR-GOV1-013
required docs-first closure. We could not establish a complete original
acceptance tuple. These remain defects of the historical delivery.

Under the owner's current instruction to correct this source, the delegated
maintainer confirms the existing meaning of CTR-GOV1-021, ACC-GOV1-011
and their supporting observation, claim and evidence at the coordinates
below. This confirmation takes place now, without changing an accepted ID,
retroactively authorizing the previous sequence or certifying the code.

```text
BASE_HEAD = cf4b2ca56ffd0b9bfe0872b06a41942aef53fee6
ORIGINAL_CANDIDATE = 5de59f5416959cc7dde993d66276b2bc7c30f353
REVIEWED_BASE_COMMIT = cf4b2ca56ffd0b9bfe0872b06a41942aef53fee6
REVIEW_TARGET_HEAD = 090efe88d918dcdc388bfac91248a25a0e151abe
REVIEWED_SPEC_COMMIT = 090efe88d918dcdc388bfac91248a25a0e151abe
CURRENT_BASE_HEAD = e514f1794b4932f3035b14a41b395dd7adaddf09
REVIEWER_ID = Codex/review_authority (independent, no authorship)
FINAL_ACCEPTED_HEAD = 090efe88d918dcdc388bfac91248a25a0e151abe
ACCEPTANCE_ACTOR = Codex, delegated by mayf3 for this source correction
ACCEPTED_AT = 2026-12-31T14:17:32+08:00
SPEC_BLOB = eabf9f02ed3bc37635741733b395412a526a199b
SEMANTIC_DELTA_AFTER_REVIEW = NONE
```

Independent review compared the 50 added lines to the unchanged earlier
Decisions and Contracts. The reviewed and accepted Spec bytes match.
The subsequent CI change in #55 leaves that blob unchanged. In #54 the
M4 record changed status only, its dated index entry remained and eight
proposal-only implementation files left. Its original missing fields are
documented in the index and remain frozen. The separate implementation
repair must still pass the typed withdrawal and route tests.

## Sequence and stop

1. Apply the adopted boundary protocol and CTR-RS-006 to the actual PR
   integration. #55 separates base-owned comparison from candidate tests.
   Verify enforcement through actual required checks and independent readback.
2. SUPERSEDE the complete historical-predecessor authority, docs first.
   Review the proposed head and the final atomic lifecycle change separately.
   Only after integration may a REUSE change retire the shared adapter.
3. REUSE the accepted rules for validator repairs, the package and the
   upgrade instructions. Verify the manifest, fresh and previous inventories,
   failure without writes, explicit retirement, repetition and rollback.
   Preserve all prior pins. No change to any consumer checkout.

The overall plan is EXEC_PLAN. Branch settings and authority succession
use CONTROLLED assurance. The bounded validators use DURABLE assurance.
A changed relevant premise, failed required check or material base movement
reopens the affected step only. Stop on verified source integration and
independent final review. Local adoption remains a separate decision.
