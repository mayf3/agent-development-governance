# Changelog

## Unreleased — 2.0.0-rc.17

- Remove the dedicated historical predecessor adapter and its registration
  from new distributions after the docs-only succession in #56. The general
  replacement checks still require governing identity. Prior pins are unchanged.
- Refuse upgrades before writing when a retired managed path remains, even
  with the dirty-file override. Existing users retain control of removal.
- Compare withdrawn records recursively, keeping JSON booleans distinct
  from numbers. Reject contradictory required-evidence states and same-stage
  implementation of a detected live authority gap. Preserve v1 inspection.
- Clarify current route schema v2, retained local indexes and rollback.
  The format guide moves to 1.2.0. No new route schema or stable tag.
- Source only. #55 and #57 separate candidate tests and trusted comparisons.
  The owner enabled strict PR checks on main. See the
  [source review](docs/changes/SOURCE_SELF_REVIEW.md).

## Unreleased — 2.0.0-rc.16

- Add a terminal `withdrawn` status for proposed Specs (`CTR-GOV1-021`, a strictly
  additive amendment of `AGENT_DEVELOPMENT_GOVERNANCE_V1` with `OBS-GOV1-005`,
  `CLM-GOV1-004`, `EVD-GOV1-004` and `ACC-GOV1-011`). A proposal that will not be accepted keeps its
  record and index row, changes `status` alone, and carries no implementation: the
  validator, schema, fixtures and tests that existed only for it leave in the same
  change. The transition validator accepts `proposed -> withdrawn`, rejects every
  other transition into or out of `withdrawn`, a record created as withdrawn, a
  record governed by a withdrawn Spec, a withdrawn successor that retires what it
  named, a withdrawal that adds or drops any key, and any change to a withdrawn
  record; a withdrawn successor carries no edge, so the authority it named stays
  free to be superseded later. The Spec format page moves to `FORMAT_VERSION 1.1.0`; the frontmatter schema
  and the PREFLIGHT and REVIEW modes follow. Consumers pinned to an earlier checker
  keep the three-status rule until they re-pin.
- Withdraw `AGENT_WORKFLOW_CONFORMANCE_M4_V1`, the first use of that status: its
  subject and only record had moved to `mayf3/agent-control` (#51), which re-filed
  the proposal with its schema, validator, fixtures and tests (#1404 there). The
  record stays, `status` alone changes, and the four implementation paths leave.
  The distribution is unchanged.

## Unreleased — 2.0.0-rc.15

- Accept `AGENT_REPOSITORY_SCOPE_V1` and distribute the repository scope
  protocol, schema and read-only checker: a closed-world charter that assigns
  every direct child of a scope root to a declared responsibility, keeps root
  files under one entrypoint owner, homes each document kind once, and
  ratchets legacy debt against a trusted base, including re-declared, stale
  and resolved entries. PREFLIGHT and REVIEW reference it, and CI runs it on
  this repository. Module 26 proves the scope, transfer, denylist, layering,
  placement and ratchet properties in core Lean 4. This repository declares
  its own charter, moves its loose root and `docs/` documents into their
  homes and registers its remaining violations as reviewed legacy debt.
- Empty this repository's legacy ledger. The platform implementation (gate
  and operations scripts, mechanism models, their design specs, the shared
  workbench bridge, the archived workflow definitions and the M4 conformance
  record) and the remaining business packets move to `mayf3/agent-control`
  with the tests that read them; a job there keeps them running. The
  rule-evolution example compares a frozen copy of its JSONL reader. The
  distribution is unchanged.
- Accept `AGENT_REPOSITORY_SCOPE_V2`, the whole-authority successor of the
  scope spec with one change: a scope root whose directory no longer exists
  in the candidate tree may be retired (`ROOT RETIRED`). Docs-only; the
  checker, protocol text and tests follow under `REUSE` once it is accepted.
- Implement `AGENT_REPOSITORY_SCOPE_V2`: against a base, the checker reports
  `ROOT RETIRED` when a scope root's directory is gone from the candidate tree
  and still refuses to drop a root whose directory exists or to retype one. The
  protocol text says so; Module 27 (`formal/ScopeRootRetirement.lean`) proves the
  census identity behind it in core Lean 4.
- Adopt the boundary protocol in this repository: `.agents/local/repository-boundary.json`
  declares layer 0 and forbids personal home paths, bound addresses, instance
  identities and the business artifact directories that left; CI runs the checker with
  a trusted-base ratchet. Two frozen Spec lines are registered.
- Bump the working candidate to `2.0.0-rc.15`. The scope protocol changed normative
  meaning while the candidate still said `rc.14`, which this repository's release
  constraint does not allow; `rc.14` is the boundary protocol as of commit `e7663b4`,
  and every later state is identified by its exact commit. The README states what
  belongs in this repository and links the documentation and Spec indexes. The owner's
  original format-correction brief joins its records under `docs/changes/`.


## Unreleased — 2.0.0-rc.14

- Distribute the repository boundary protocol, declaration schema and
  standard-library checker. Locally adopted rules gate preflight and review.
  Compare the candidate with a trusted snapshot before merge. Consumers
  own their policies and review exceptions individually.

## Unreleased — 2.0.0-rc.13

- Add a separate, opt-in read-only check for the single reviewed historical
  predecessor in AGENT_HISTORICAL_PREDECESSOR_V1. It uses public Git refs,
  committed bytes and a previously accepted local adoption. The original
  JSON validator, schema, and other transitions retain all existing checks.

## Unreleased — 2.0.0-rc.12

- Add an optional frozen comparison of governance rules, a model conformance example and a bounded progress proof.
- Check complete JSONL observations and distinguish unavailable evidence from passing observations. Missing or empty inputs may now withhold preflight. Review the selected checks before adoption.

## Unreleased — 2.0.0-rc.11

- Add consolidation examples to the repository quality guide. Separate
  common maintenance from public access and authority to write state.
  Exercise branch reuse, rollback, restart and queued retry with synthetic
  counterexamples. Keep existing acceptance and operation boundaries.

## Unreleased — 2.0.0-rc.10

- Distribute the accepted repository quality baseline. Review actual reader
  tasks, the affected documentation and the scope of publication. Preserve
  emergency containment and local adoption boundaries.
- Apply the accepted privacy rule to public and private changes. Add
  name-free layout summaries and a local history review helper. Do not
  replace differing local content outside the prior distribution lock.
- Add a portable read-only Git layout inspector. Review thresholds are
  advisory. There is no new route key, automatic adoption or release gate.

## Unreleased — 2.0.0-rc.9

- Apply the existing model-guided practice to decisions by tools, people
  and shared workflows. Include a paired counterexample and a recovery check
  when relevant. Preserve existing authority, approval and proof boundaries.
- Show Git mode differences separately from byte equality in the source
  integration diagnostic. Keep existing exit codes and stable pins.

## Unreleased — 2.0.0-rc.8

- Preserve ordinary POSIX permissions of existing vendored Python tools
  on replacement. Special bits are excluded. New files keep the existing
  defaults. Fail replay on candidate permission drift.
- Qualify build and launch observations in the existing model-to-code
  guidance and record, with no new universal tool or approval stage.

## Unreleased — 2.0.0-rc.7

- Point new consumer indexes and the proposed adoption template at the
  accepted V1 workflow and authority. Retain the V0 format and existing
  consumer-owned indexes. Stable `v1.1.0` remains unchanged.
- Separate route review from conformance in PR and record templates. Test
  the installed instructions and route choices using the real distribution.
- Report replay coverage and literal installed references, restrict child
  process inputs and reject empty or incomplete comparisons.

## Unreleased — governance flow v9 (workbench-first)

- Archive the two live production workflow baselines to eliminate orphan
  state: `global-stall-governance-recovery-v1` v8 (`d0f29c77`, PUBLISHED,
  digest `6863ee3f…`) and the blog domain `bip_article_pipeline_v5_blog_author_202609`
  v10 (`e4d53299`, PUBLISHED, digest `085ec26f…`, marked as a transitional
  historical baseline superseded by the workbench reference-mode pipeline).
  Read-only exports from the production store; no writes, no schema changes.
- Author governance flow v9 (`v9-workbench-first`) as a proposal record bound
  to the Workflow Authoring API contract: inherits the battle-tested v8
  contracts (HR step_1 intake, CTO step_2 execution, HR step_3 acceptance,
  engine-aligned five-field `return_3_2` return schema verbatim, cross-domain
  dispatch to the target domain's sole DOMAIN_OWNER, R3 fail-closed Owner
  escalation) and adds three rules: control-plane thinning (≤4096-byte
  reference-only payloads, inline bodies forbidden), workbench-first routing
  (platform/interaction gaps use `mayf3/mayf3-hybrid-workbench` provisioner
  and `mayf3/dsh-agent-core` transport-morphism exchange), and a
  git-committed acceptance hard gate (pushed branch/PR + full 40-hex SHA +
  test exit code 0, else `return_3_2`).
- Close the SMV3 evidence-edge schema drop operationally: `advance_2` /
  `advance_3` now declare non-null, allowlisted (`additionalProperties: false`)
  submission schemas.
- Add an M4 conformance record binding v9 to the current primitives main
  (`e46a165…`) theorems (ReflexiveAutonomy + WorkbenchArtifact.Provisioning)
  with the axiom audit and honest-boundary clause; formal symbol names are
  traced here and in governance documents only, never in node instructions
  (mechanically enforced by the new test suite).
- Additive records and tests only; distribution manifest unchanged
  (`build_manifest.py --check` stays current). This PR does not change
  governance semantics of any accepted Spec.

## Unreleased — 2.0.0-rc.4

- Implement accepted `AGENT_MODEL_GUIDED_DEVELOPMENT_V1` as a continuing
  development practice in the self-contained `.agents/README.md`, root Agent
  entrypoint, and existing Change Brief, Review Record, and Conformance Record.
- Assess behavior changes proportionally; require explicit models for critical
  mechanisms; actively reuse shared knowledge and prioritize suitable formal
  verification for stable high-value properties. Keep model, implementation,
  and original-outcome evidence distinct, with owned and triggered proof deferral.
- Feed counterexamples back without weakening original acceptance; preserve
  bounded authorized repairs and all existing authority/proof gates.
- Pin the supplemental primitives method guide; keep the distributed rule usable
  without external access. No new platform, schema, validator, skill, or automatic
  consumer upgrade is introduced; all accepted Spec bytes remain unchanged.
- Advance the existing major prerelease candidate and rebuild its manifest.
  The addition is a backward-compatible guidance/template extension within the
  2.0.0 candidate series. Stable publication remains v1.1.0; consumer-local
  exact-revision adoption and real project application remain separate.

## Unreleased — 2.0.0-rc.3

- Extend registered historical `supersedes` format correction from dict to
  lists containing illegal whole-authority references, including list[dict].
  Only correction to precisely `[]` is eligible; unresolved candidate defects,
  nonempty replacements, unregistered changes and ordinary immutable metadata
  changes remain rejected. Keep legal legacy retirement references immutable.
- Expose dedicated record candidate markers and successful FORMAT_CORRECTION
  output; preserve backlink, lifecycle and all other validation gates.
- Rebuild the deterministic distribution manifest. This remains a prerelease
  candidate requiring upstream review and explicit consumer adoption.

## Unreleased — 2.0.0-rc.1

- Correct `validate_governance_route.py`: Head/Base movement requires explicit
  DELTA or FULL scope, not automatic full re-review; preserve final-Head checks.
- Require bounded scope reasons and impact evidence; FULL identifies initial
  review, an accepted full-review gate, or genuinely unbounded impact.
- Require a concrete dependency diagnosis for stopping load-bearing Spec gaps;
  invalid/incomplete diagnosis never authorizes unsafe work.
- Reject open Blockers with YES on affected readiness; permit unrelated work
  when the blocked boundaries are explicit, never an empty/N/A-only escape.
- Synchronize grammar, protocol, modes, schema, and existing templates. Freeze
  delivery scope/gates, retain real-risk stops, count rounds by original outcome,
  reuse current records, and separate authorized recovery from optional redesign.
- Remove stale current-state summaries without editing accepted Spec bytes or
  deleting historical evidence. Stable release remains v1.1.0.
- MAJOR prerelease: stopping-gap and movement route inputs gain required detail
  when evaluated by this candidate. Current decisions require route schema v2
  and explicit blocker scope; v1 remains available only via --legacy-inspection,
  never current-readiness validation. No historical rewrite or automatic activation.
- Cross-turn delivery behavior remains policy, not an implemented scheduler or
  semantic authority verifier. Tests exercise routing and distribution only.

## 1.1.0 — 2026-09-19

- distribute the accepted `AGENT_MODEL_CONVERGENCE_V1` development obligation
  into the vendored grammar for the first time (REUSE implementation of its
  distribution Contracts; accepted Spec bytes unchanged):
  - `.agents/README.md` gains a self-contained model-convergence and
    retirement section: affected-work trigger, the same-responsibility
    duplication test, preserved distinct entities, RETAIN / RETIRE / MIGRATE /
    TEMPORARY_BRIDGE dispositions, subtraction-first preference, stable
    supported public facade versus temporary migration bridge, and retirement
    without historical-evidence deletion;
  - PREFLIGHT mode gains a conditional affected-work convergence probe with
    six bounded questions; unrelated tasks keep the short route with no
    global census, empty matrix, or new approval;
  - REVIEW mode gains a conditional convergence-exit review: new path usable,
    retired executable path excluded from normal/fallback/recovery routes,
    recovery non-revival, unknown coverage stays unknown, and retirement is
    not historical-evidence deletion;
  - Change Brief and Review Record templates gain conditional convergence
    fields that are skipped when `MODEL_CONVERGENCE_APPLICABLE = NO`;
- parallel or multi-Agent work remains optional; actual writes still follow
  the existing attributable-authorization and isolated-write-surface rules;
  no new ledger, mandatory Agent role, scoring service, approval workflow, or
  blocker class is introduced, and no proposed authority
  (`AGENT_RELEASE_RECOVERY_ASSURANCE_V1`, `AGENT_REPOSITORY_QUALITY_V1`,
  GitHub enforcement) or the non-normative evidence-led refactoring guide is
  activated;
- add distribution-tool regressions for vendored-surface self-containment
  (no source-only authority-path references) and convergence-surface
  presence; six distribution canary decisions recorded under
  `docs/rationale/model-convergence/DISTRIBUTION_CANARIES.md`;
- version surfaces 1.0.3 -> 1.1.0 (MINOR: backward-compatible additive
  guidance and template fields per `docs/releases/VERSIONING.md`); release
  doc added; manifest rebuilt.

## 1.0.3 — 2026-09-05

- extend the transition validator to raw, unnormalized whole-authority
  successor chains of any legal depth: a superseded record may backlink a
  successor that is itself superseded, provided every chain terminates at an
  accepted authority (cycles and proposed-chain terminations are rejected);
- accept raw historical superseded records that predate the current
  frontmatter schema and omit the `governed_by`/`supersedes` array fields
  (treated as empty); active proposed/accepted records still require
  well-formed arrays;
- keep every existing rejection unchanged: premature predecessor retirement,
  premature backlinks, nonexistent predecessors/successors, multiple
  successors, cycles, forked current authority, mutation of accepted
  normative fields, partial supersession, and reactivation of superseded
  authority;
- reject a superseded successor carrying a newly activated supersession edge;
- add the real three-generation consumer chain
  (`AGENT_REPO_KNOWLEDGE_GOVERNANCE_V1` -> `AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V0`
  -> `AGENT_DEVELOPMENT_GOVERNANCE_ADOPTION_V1`) as a regression fixture;
- carry forward the v1.0.2 publication-remediation record; the v1.0.0,
  v1.0.1, and v1.0.2 tags remain immutable historical releases.

## 1.0.2 — 2026-09-03

- carry forward the v1.0.1 proposed-successor transition fix without changing
  validator or accepted Product Authority semantics;
- repair the stable-publication record after v1.0.1 was published without
  closing its required named-consumer release-note gate on the exact final Head;
- explicitly record that `mayf3/svc-workflow` PR #22 remains a separate Draft
  consumer adoption and is not modified, accepted, marked Ready, or merged by
  this upstream release;
- require PR #22 to re-vendor the exact reviewed v1.0.2 tag commit and rerun
  repository-local tests, independent audit, and Owner acceptance;
- retain the v1.0.0 and v1.0.1 tags as immutable historical releases; do not
  move, overwrite, or retroactively relabel either tag.

## 1.0.1 — 2026-09-03

- allow an accepted predecessor and a proposed whole-authority successor to
  coexist while the successor declares future replacement intent;
- keep the predecessor active and unbacklinked until authorized acceptance;
- preserve atomic accepted-successor lifecycle closure and reject premature
  predecessor retirement or backlink mutation;
- add transition-validator regression tests for proposal coexistence, premature
  transition, missing predecessor, and final atomic acceptance;
- clarify the adoption template and schema description without changing any
  accepted authority Spec bytes;
- retain v1.0.0 as an immutable historical release and require consumers blocked
  by this defect to adopt a newly reviewed exact v1.0.1 revision.

## 1.0.0 — 2026-09-01

- publish the first stable Governance V1 distribution as `v1.0.0`;

- implement independent Authority, Plan, and Assurance routing;
- separate Product Authority from one-operation Execution Mandates;
- add compact Change Brief, ExecPlan, Execution Mandate, and Controlled Runbook artifacts;
- formalize load-bearing `SPEC_GAP`, Evidence reviewability, live authority gaps, and candidate/Base movement;
- close Reviewer blocker classes and legal source namespaces;
- make affected-Contract review default while retaining full audits for controlled, release, and unbounded surfaces;
- add deterministic route-consistency validation without claiming semantic review;
- add four targeted regressions and three route-distinct canaries;
- keep consumer adoption exact-commit, local, and forward-only;
- do not implement Operational Layer, modify consumers, or create a governance platform.

## 0.2.0-draft.1

- add narrow legacy-authority retirement and cross-record transition validation;
- retain strict active IDs, accepted semantic immutability, and no partial supersession.

## 0.1.0-draft.1

- initial semantic grammar, Spec lifecycle, four Skill modes, templates, exact-source vendoring, manifest integrity, and qualified conformance.
