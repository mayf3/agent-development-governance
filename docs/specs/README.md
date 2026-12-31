# Governing Specs in this repository

The reusable syntax contract is `.agents/protocol/SPEC_FORMAT_V0.md`.

This directory contains repository-local governing Specs. It does not contain the shared distribution files themselves.

Lifecycle:

```text
proposed | accepted | superseded | withdrawn
```

`withdrawn` is terminal and reachable only from `proposed`: a proposal that will not
be accepted keeps its record and index row, with the reason, and carries no
implementation (`AGENT_DEVELOPMENT_GOVERNANCE_V1`, `CTR-GOV1-021`).

Implementation progress, verification coverage, runtime state, and conformance are recorded separately.

## Current index

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| `AGENT_DEVELOPMENT_GOVERNANCE_BOOTSTRAP_V0` | superseded | implementation | contracts | Bootstrap the initial reusable governance distribution and its integrity tooling |
| `AGENT_OPERATIONAL_LAYER_V1` | accepted | implementation | contracts | Define bounded task Skills and a typed, non-normative repository-local Record corpus |
| `AGENT_DEVELOPMENT_GOVERNANCE_V1` | accepted | implementation | contracts | Replace the single heavy non-mechanical route with independent Authority, Plan, and Assurance decisions while preserving V0 protections |
| `AGENT_SIX_PACK_DELIVERY_PROFILE_V1` | accepted | implementation | contracts | Define a faithful six-role software-delivery profile with exact-commit handoffs, mutation hardening, and independent final QA |
| [`AGENT_MULTI_REPO_SIX_PACK_HOST_V1`](AGENT_MULTI_REPO_SIX_PACK_HOST_V1.md) | accepted | implementation | contracts | Define shared worker pool hosting across repositories, bounded writes, lease recovery, and controller authority limits |
| `AGENT_MODEL_CONVERGENCE_V1` | accepted | implementation | contracts | Define historical-model convergence and subtraction-first refactoring; distributed since v1.1.0, with consumer-local adoption still required |

`AGENT_MODEL_CONVERGENCE_V1` is accepted source-repository authority on `main`; its distributed implementation shipped in v1.1.0. The [author scenario probes](../rationale/model-convergence/SCENARIO_REVIEW.md) and PR #16 acceptance discussion are historical provenance, not pending activation steps. Source acceptance, distribution publication, consumer adoption, and actual cleanup remain distinct.

`AGENT_OPERATIONAL_LAYER_V1` is accepted and active on `main`.

Its implementation progress, verification coverage, conformance, and release state remain separate from Spec lifecycle. PR #5 does not supersede, amend, implement, or silently reparent it.

`AGENT_SIX_PACK_DELIVERY_PROFILE_V1` is accepted source-repository authority on `main`, governed by Governance V1 and Operational Layer V1. That source acceptance does not activate a six-Agent runtime, change consumers, or authorize consumer product work; runtime implementation and consumer use remain separate.

The `accepted` Governance V1 and `superseded` V0 rows describe the authority currently active on `main`. Governance V1 supersedes only V0 and carries the compatible Operational Layer forward without changing that authority's accepted frontmatter. Future Operational Layer implementation must re-run PREFLIGHT against the exact active Governance V1 and exact accepted Operational Layer revisions; any conflict or semantic parent change requires a separate authority action.

## Bootstrap note

The one-time bootstrap exception is historical and ended when `AGENT_DEVELOPMENT_GOVERNANCE_BOOTSTRAP_V0` became accepted on `main`. It must not be reused for this or any later governance change.

## Proposed release and recovery assurance

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_RELEASE_RECOVERY_ASSURANCE_V1`](AGENT_RELEASE_RECOVERY_ASSURANCE_V1.md) | proposed | implementation | contracts | Define bounded release-artifact, object-role, failure-prestate, test-dimension and recovery-evidence obligations |

This independent docs-only proposal has [source excerpts and mappings](../rationale/release-recovery/SOURCE_MAPPING.md) and [non-authoritative author scenarios](../rationale/release-recovery/SCENARIO_REVIEW.md). It reuses accepted model-convergence obligations without editing them, and does not depend on or modify PR #17. Proposal, source acceptance, distribution implementation/release, consumer-local adoption, and real deployment/recovery verification remain separate. No distribution, consumer, or production behavior is activated by this authoring change.

## Model-guided development

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_MODEL_GUIDED_DEVELOPMENT_V1`](AGENT_MODEL_GUIDED_DEVELOPMENT_V1.md) | accepted | implementation | contracts | Make proportional mathematical modeling, active reuse, suitable formal verification, implementation mapping, and counterexample feedback a continuing development practice |

This independently reviewed docs-only authority preserves existing accepted authority and
uses the [current delivery record](../changes/MODEL_GUIDED_DEVELOPMENT.md).
It defines a development practice, not a new mathematical-primitive taxonomy or
platform. Source acceptance is active on `main` since [PR #24](https://github.com/mayf3/agent-development-governance/pull/24),
commit `fe778fdfb833c7e9575769ee536865d6a35701ce`. The distribution first included
this practice in `2.0.0-rc.4`. See [current status](../../README.md#current-status)
for the working candidate and stable release. Consumer adoption remains separate. Existing consumer pins,
product requirements, and runtime remain unchanged.

## M4 workflow conformance

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_WORKFLOW_CONFORMANCE_M4_V1`](AGENT_WORKFLOW_CONFORMANCE_M4_V1.md) | withdrawn | implementation | contracts | Withdrawn 2026-12-31, re-filed in `mayf3/agent-control` (#1404 there). Declared four-layer asset isolation, workspace anti-zombie registries, R0–R3 risk admission, cross-workspace evidence chains, and three hard workflow-edge admission rules (non-null evidence schemas, mandatory review RETURN edges, no execution-bias hints) |

Withdrawn on 2026-12-31 under `CTR-GOV1-021`. [PR #37](https://github.com/mayf3/agent-development-governance/pull/37)
proposed it here with a schema, validator, fixtures and tests that the
[distribution manifest](../../distribution/manifest.json) never carried. Its
subject — platform workflow definitions — and its only conformance record moved to
`mayf3/agent-control` (#51), so it could be neither accepted here nor justified here.
The record stays as proposed except for its status — its frontmatter still lacks the
`owners` and `superseded_by` keys the schema requires, and a withdrawn record may not
be edited; the schema, validator, fixtures and tests left this repository in the same change and were re-filed in
`mayf3/agent-control` with the proposal ([mayf3/agent-control#1404](https://github.com/mayf3/agent-control/pull/1404)),
where acceptance is that repository's decision. The ID is not reused.

## Repository quality

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_REPOSITORY_QUALITY_V1`](AGENT_REPOSITORY_QUALITY_V1.md) | accepted | implementation | contracts | Review repository responsibilities, documentation, verifiable use and the actual scope of public releases |

The [reference mapping](../rationale/repository-quality/SOURCE_SELECTION.md)
and [author scenarios](../rationale/repository-quality/SCENARIO_REVIEW.md)
describe the design of the baseline. [PR #17](https://github.com/mayf3/agent-development-governance/pull/17)
activated the source rule at `6316df1b1450b3ec0f62843f53de74257e38f5dd`.
See the [distributed guide](../../.agents/protocol/REPOSITORY_QUALITY_V1.md)
and [current status](../../README.md#current-status).
Source acceptance, distribution, exact local adoption and evidence of successful
use or release are separate decisions.

## Repository privacy

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_REPOSITORY_PRIVACY_V1`](AGENT_REPOSITORY_PRIVACY_V1.md) | accepted | implementation | contracts | Keep personal private information out of repository changes, migrations and delivery evidence, including private destinations and newly exposed history |

[PR #41](https://github.com/mayf3/agent-development-governance/pull/41)
activated the source rule at `14c4159fc6e9d75e5301ca3d91649ede0dd2619f`.
The [repository quality guide](../../.agents/protocol/REPOSITORY_QUALITY_V1.md)
covers private and public handoffs. Product data use stays under its
own authority. Distribution and exact local adoption are separate steps.

## Historical predecessor verification

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_HISTORICAL_PREDECESSOR_V1`](AGENT_HISTORICAL_PREDECESSOR_V1.md) | accepted | implementation | contracts | Check one historical whole-Spec transition against the original Git files |

The Owner-delegated maintainer accepted the independently reviewed proposal
`9ecb7f2c4d018bd0559553f254ea2536f2979e8b` against
`83844d16a6250351b0f15bb68a8c82f5402b0453` on 2026-12-29.
Only the index layout changed before acceptance. Activation requires final
delta review and main integration through PR #44. Acceptance covers the
source rule only. Distribution and consumer adoption remain separate.

## Repository scope

| Spec ID | Status | Kind | Implementation authority | Purpose |
|---|---|---|---|---|
| [`AGENT_REPOSITORY_SCOPE_V1`](AGENT_REPOSITORY_SCOPE_V1.md) | superseded | implementation | contracts | Give every repository a closed-world charter: a project statement, declared responsibilities, an owner for every unit at a scope root, one home per document kind, entrypoint-only root files, and a legacy ratchet that also decides re-declared, stale and resolved entries |
| [`AGENT_REPOSITORY_SCOPE_V2`](AGENT_REPOSITORY_SCOPE_V2.md) | accepted | implementation | contracts | Whole-authority successor of V1 with one change: a scope root whose directory no longer exists in the candidate tree may be retired (`ROOT RETIRED`), so a repository that empties a scope root still has a valid charter; everything else is restated unchanged |

The [scope protocol](../../.agents/protocol/REPOSITORY_SCOPE_V1.md),
[schema](../../.agents/schemas/repository-scope.schema.json) and
[checker](../../.agents/tools/check_repository_scope.py) distribute the rule;
[Module 26](../../formal/RepositoryScopeAndPlacement.lean) proves its scope,
transfer, denylist, layering, placement and ratchet properties in core Lean 4, and
[Module 27](../../formal/ScopeRootRetirement.lean) proves that retiring a scope root
without children leaves the census unchanged.
V2 is accepted and replaces V1; it was a docs-first change, and the checker,
protocol text and tests follow under `REUSE`.
The checker blocks positions; the semantic review is recorded as `SCOPE_REVIEW`.
This repository declares its own charter in `.agents/local/repository-scope.json`
and registers its pre-existing violations as reviewed legacy debt. The
charter becomes active on merge of the reviewed content into `main`. Legacy
migration in each repository, consumer adoption and the removal of business
content from this repository are separate steps.
