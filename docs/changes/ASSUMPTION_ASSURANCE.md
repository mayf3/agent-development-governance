# Assumption evidence binding — bounded distribution delivery

## Authorization and route

On 2026-12-01 the owner requested: “你直接帮忙改相关的仓库吧，通过 remote desktop”. The immediately preceding discussion identifies `mayf3/primitives` and `mayf3/agent-development-governance`, with existing conformance, assumption probes and Evidence Graph reused. This is attributable authorization for this bounded repository change, not evidence of production acceptance. The parent coordinator owns remote integration; this author changes only the isolated governance candidate.

```text
TARGET_REPOSITORY = mayf3/agent-development-governance
BASE_HEAD = 06ab8bebd67f0dcdfdd48bcff6848755f4f84510
CURRENT_BASE_HEAD = 06ab8bebd67f0dcdfdd48bcff6848755f4f84510
ISOLATED_WRITE_SURFACE = codex/assumption-assurance-20261201 in dedicated worktree
GOAL_OR_TARGET = bind premise evidence to the actual tested and used subject through existing conformance guidance and records
CURRENT_GAP = the distributed guidance names snapshot and revision binding but leaves actual input/subject identity and use-time invalidation implicit
AUTHORITY_ACTION = REUSE
PRIMARY_AUTHORITY = AGENT_MODEL_GUIDED_DEVELOPMENT_V1 at BASE_HEAD
RELATED_AUTHORITIES = AGENT_DEVELOPMENT_GOVERNANCE_V1 at BASE_HEAD
IMPLEMENTATION_AUTHORITY = contracts
PLAN_LEVEL = BRIEF
ASSURANCE_LEVEL = DURABLE
ROUTE_STAGE = IMPLEMENTATION
AUTHORITY_ACCEPTED_IN_BASE = YES
MUTATION_AUTHORIZATION = VALID, owner's current Remote Desktop instruction
ISOLATED_WRITE_SURFACE_CONFIRMED = YES
SPEC_GAP_DEPENDENCY = NONE
IMPLEMENTATION_ALLOWED = YES within existing Contracts
OPERATION_ALLOWED = NO
MERGE_READY = NO, independent exact-candidate review pending
```

## Scope and semantic basis

`CTR-MGD-005` requires separately justified premises; `CTR-MGD-006` binds implementation and invalidates affected claims; `CTR-MGD-007` separates model, implementation and original acceptance; `CTR-MGD-009` limits blockers to dependent work; `CTR-MGD-010` distributes self-contained guidance through existing records while preserving accepted Spec bytes.

The change clarifies actual subject/input identity, final-artifact identity, use-time environment/instance binding, known invalidation inside a TTL, measurement limitations, and targeted positive/negative controls. It reuses the existing conformance protocol and Change/Review/Conformance templates. The working prerelease and distribution manifest advance together because distributed bytes change.

Accepted Specs, Skills, validators, route schemas, required-check settings, real consumers, production operations and stable release tags stay outside this implementation. No new registry, approval axis, universal gate or confidence score is introduced. Runtime probes and their mechanical checks remain with primitives and the owning consumer.

## Local observations and modeling assessment

The original checkout is on an older active branch with unrelated untracked work. This candidate starts clean from the exact base above; the original checkout is untouched. At that base, the protocol already covers assumptions, negative controls, freshness and product acceptance, and the governance tools check route/lifecycle/distribution integrity rather than semantic truth.

This is distribution guidance under existing evidence contracts, not a runtime mechanism or new theorem. The load-bearing distinction is: a statement naming subject A is not evidence that the probe consumed A, and an observation of A does not automatically establish the same premise for the current use of B. The related primitives implementation is coordinated separately; its test status is not imported as governance acceptance.

## Verification plan and scope

Run the existing manifest, unittest and diff checks; compare accepted authority and Skill bytes with the base. Freeze a clean candidate and exercise the actual vendor CLI against a disposable synthetic consumer: dry-run writes nothing, proposed adoption verifies structurally but fails `--require-accepted`, and an explicitly synthetic accepted adoption passes. Inspect scenario decisions separately from execution evidence.

No test result, independent review or consumer adoption is claimed before it is observed. The distribution exercise cannot prove a production probe executed, the environment remained unchanged, or any product completed its original acceptance.

## Current delivery state

```text
IMPLEMENTATION_STATE = COMPLETE
DISTRIBUTION_VERIFICATION = PASS on frozen candidate; receipt below
AUTHOR_SCENARIO_REVIEW = six bounded textual decisions recorded below
INDEPENDENT_REVIEW = PENDING
STABLE_PUBLICATION = NO
REAL_CONSUMER_ADOPTION = NOT_EVALUATED
PRODUCTION_PREMISE_VERIFICATION = NOT_EVALUATED
NEXT_REAL_ACTION = independent affected-Contract review of the exact final candidate
DONE_WHEN = self-contained guidance and records updated, exact candidate checked and independently reviewed, actual scope reported
EXPANSION_TRIGGER = concrete accepted-authority conflict or an affected verification failure
```

The parent records final integration and independent-review coordinates without requiring the candidate to contain its own final SHA.


## Author scenario decisions

These are author-side reviews of the written guidance, not executed probes or
independent acceptance:

| Scenario | Guidance result |
|---|---|
| Context declares A while the actual hashed input is B | Reject evidence reuse for A; do not claim A's premise disproven |
| A was tested but B is admitted, including different builds of one source commit | Compare final object identity; the old PASS cannot satisfy B's dependent claim |
| Receipt is within TTL but its process restarted or authorization was revoked | The affected claim loses applicability before time expiry |
| Signed provenance and complete metadata exist without a real worker observation | Retain origin/binding scope; initialization and original acceptance stay unestablished |
| Required probe evidence is unavailable | Keep the reason UNKNOWN and apply the dependent action's existing failure behavior |
| An independently authorized repair does not rely on that premise | Continue its existing route without claiming the unresolved guarantee |


## Executed distribution verification

Executed on the clean candidate `f46c51b1c9607055c035a4980637593c3fc5048d`
on 2026-12-01 through Remote Desktop Commander:

| Check | Observed result |
|---|---|
| `python3 -m unittest discover -s tests -v` | 153 tests, exit 0, OK |
| `python3 tools/build_manifest.py --check` | Exit 0, distribution manifest current |
| `git diff --check` | Exit 0 |
| Base-to-candidate comparison of `docs/specs/` and `.agents/skills/` | No changed paths; accepted authority and Skill bytes preserved |
| Real vendor CLI with exact source commit, default dry run | Exit 0; temporary target remained empty |
| Proposed adoption apply and byte verification | Both exit 0 |
| Proposed adoption with `--require-accepted` | Exit 1, rejected: adoption is not accepted |
| Explicit synthetic accepted adoption and accepted verification | Both exit 0 |
| Source cleanliness after verification | Clean |

The vendor command used `--source-commit` set to the exact candidate above,
`--prepared-by synthetic-assumption-binding-check`, and a disposable temporary
target. Only the accepted-path fixture used
`--accepted-by synthetic-test-actor-not-owner`; it is not owner acceptance or
real consumer adoption. No verification bypass flag was used.

This receipt-only follow-up changes no distributed bytes. Its manifest is
byte-identical to the tested candidate, so the exact-commit distribution results
remain attributed to that candidate; they are not silently reported as tests of
a later revision. Independent review and any integration remain for the parent.
