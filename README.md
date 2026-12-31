# Agent Development Governance

A versioned development grammar, Spec-governance protocol, and reusable Agent Skill for repositories developed across many Agent sessions.

```text
what we observed
-> what we think it means
-> what we decided
-> what the system must guarantee
-> what was implemented or operated
-> what the Evidence actually verifies
```

It is not a central product authority. A consumer adopts an exact immutable source revision and remains owner of its Product Direction, Architecture, Specs, acceptance actors, code, runtime, and operations.

## What belongs here

This repository is the distribution source of Agent development governance and
nothing else. Its [charter](.agents/local/repository-scope.json) states the project,
six responsibilities, five scope roots and no legacy entries; its
[boundary declaration](.agents/local/repository-boundary.json) places it at layer 0
and names the binding forms it must never carry. It holds no business workflow,
order or template, no platform gate, operations script or shared SDK, no deployment
endpoint or instance identity, and no personal home path.
[Repository-local governance](.agents/local/README.md) records both declarations.

## Try a repository review

Maintainers and Agents can start with a local Git checkout, Python 3.10+
and Git 2.43+. No service or credentials are needed for this example.
Run these commands from the checkout root.

```sh
python3 -IB .agents/tools/repository_layout.py . --head HEAD
python3 -B tools/build_manifest.py --check
```

Pass the checkout root to each helper. Subdirectories and bare repositories
are rejected to avoid selecting an unintended repository. Keep path listings local. Add `--counts-only` to omit filenames and
revision identifiers. For a transfer between local commits, review incoming
history with `python3 -IB .agents/tools/review_transfer.py . --base "$BASE"`.
The helper highlights selected patterns and material it could not inspect.
Human review of the actual transfer remains necessary for both private and
public repositories. Keep personal information out of submissions.

The first command prints JSON. Compare `head` with `git rev-parse HEAD`,
open the listed README, and try a documented task. The second prints
`distribution manifest is current` for an intact source checkout. A missing
local commit or stale manifest needs investigation. Neither result evaluates
the text or approves publication. For a before and after comparison, adoption
limits, public release checks and recovery see the
[repository quality guide](.agents/protocol/REPOSITORY_QUALITY_V1.md).
For local ownership rules and the read-only merge check see
[repository boundaries](.agents/protocol/REPOSITORY_BOUNDARY_V1.md).
[Contributing](CONTRIBUTING.md) covers validation and feedback.
[License](LICENSE) covers this repository.

## Current status

```text
DISTRIBUTION_VERSION = 2.0.0-rc.16
GOVERNANCE_V1_SPEC_STATUS = accepted
GOVERNANCE_V1_ACTIVE_ON_MAIN = yes
MODEL_CONVERGENCE_SPEC_STATUS = accepted
MODEL_CONVERGENCE_DISTRIBUTED = yes
REPOSITORY_PRIVACY_SPEC_STATUS = accepted
REPOSITORY_QUALITY_SPEC_STATUS = accepted
REPOSITORY_QUALITY_DISTRIBUTED = yes (working candidate)
REPOSITORY_SCOPE_SPEC_STATUS = superseded (by AGENT_REPOSITORY_SCOPE_V2)
REPOSITORY_SCOPE_DISTRIBUTED = yes (working candidate)
REPOSITORY_SCOPE_ADOPTED_HERE = yes (own charter declared; no legacy entries)
REPOSITORY_SCOPE_V2_SPEC_STATUS = accepted (whole-authority successor; a scope root whose directory is gone may be retired)
REPOSITORY_BOUNDARY_ADOPTED_HERE = yes (own declaration; layer 0)
MODEL_GUIDED_DEVELOPMENT_SPEC_STATUS = accepted
MODEL_GUIDED_DEVELOPMENT_DISTRIBUTED = yes (working candidate)
BOOTSTRAP_V0_STATUS = superseded
OPERATIONAL_LAYER_SPEC_STATUS = accepted
OPERATIONAL_LAYER_IMPLEMENTATION = not_started
ENFORCEMENT_LEVEL = manual_policy_plus_deterministic_integrity
SEMANTIC_SPEC_VERIFIER = not_implemented
SPEC_TRANSITION_VALIDATOR = implemented
HISTORICAL_PREDECESSOR_CHECK = opt-in only, requires separate Core adoption
ROUTE_CONSISTENCY_VALIDATOR = implemented
STABLE_RELEASE = v1.1.0
WORKING_CANDIDATE = 2.0.0-rc.16
WORKING_CANDIDATE_STABLE_PUBLICATION = NO
```

Governance V1 separates:

```text
new or changed long-lived obligation -> Authority action
execution complexity                 -> Plan level
failure consequence                  -> Assurance level
```

Complex work gets enough planning. Dangerous work gets stronger authorization, controls, Evidence, and receipts. Neither fact automatically creates a new Spec.

## Core rules

- only active accepted Product Authority creates long-lived Contracts;
- an Execution Mandate constrains one operation and cannot change Product Contracts;
- Investigation, Task, Brief, test, runtime, or Review comment cannot become Product Authority;
- `REUSE`, `AMEND`, `SUPERSEDE`, and `NEW` are mutually exclusive at readiness boundaries;
- a load-bearing `SPEC_GAP` stops dependent implementation, merge, or operation;
- inaccessible required Evidence is a gate failure, not automatically false evidence;
- a Controlled Runbook is an Assurance artifact, not an ExecPlan;
- live state without authority freezes expansion and requires Owner containment plus docs-first closure;
- exact candidate Head and Base movement are different facts;
- Blockers have closed classes, legal sources, counterexamples, impact, and minimal closure;
- affected-Contract review is default; full matrices are for controlled, release, explicit full, or unbounded surfaces;
- Head movement alone never requires full re-review; final-Head delta binding still applies;
- a stopping Spec gap needs a concrete dependency diagnosis, not just `LOAD_BEARING`;
- one current delivery record freezes scope/gates, tracks cumulative repair rounds, and points to the next authorized action;
- behavior changes assess affected models; critical mechanisms have reviewable models, high-value stable properties get suitable formal verification, and model/implementation/original-outcome evidence remain distinct;
- `DONE_WHEN` met without an `EXPANSION_TRIGGER` means `STOP`.

## Layout

```text
.agents/
├── README.md
├── protocol/
│   ├── SPEC_GOVERNANCE_V1.md
│   ├── REPOSITORY_QUALITY_V1.md
│   ├── REPOSITORY_BOUNDARY_V1.md
│   ├── REPOSITORY_SCOPE_V1.md
│   ├── SPEC_GOVERNANCE_V0.md        # historical compatibility
│   └── SPEC_FORMAT_V0.md
├── skills/spec-governance/
├── schemas/repository-boundary.schema.json
├── schemas/repository-scope.schema.json
├── schemas/governance-route.schema.json
├── tools/{validate_governance_route.py,repository_layout.py,review_transfer.py}
├── tools/{check_repository_boundary.py,check_repository_scope.py}
└── templates/
    ├── CHANGE_BRIEF_TEMPLATE.md
    ├── EXEC_PLAN_TEMPLATE.md
    ├── EXECUTION_MANDATE_TEMPLATE.md
    ├── CONTROLLED_RUNBOOK_TEMPLATE.md
    ├── REVIEW_RECORD_TEMPLATE.md
    └── CONFORMANCE_RECORD_TEMPLATE.md

.agents/local/{README.md,repository-scope.json,repository-boundary.json}   # this repository's own declarations

docs/                                  # documentation index: docs/README.md
├── specs/                             # accepted and proposed governing Specs
├── changes/ evidence/ rationale/ guides/ releases/ bootstrap/
formal/{RepositoryScopeAndPlacement,ScopeRootRetirement}.lean   # Modules 26 and 27
examples/{decision_review,rule-evolution}/
tests/                                 # tests of the distributed tools, checkers and models
│   └── fixtures/                       # their fixed inputs
distribution/manifest.json
tools/{build_manifest.py,vendor.py,verify_vendor.py}
```

The [documentation index](docs/README.md) lists every document home, the
[Spec index](docs/specs/README.md) every accepted and proposed governing Spec with its
status, and the [release notes](docs/releases/VERSIONING.md) the versioning policy.

## Deterministic tool boundary

`validate_governance_route.py` checks structured route consistency and known negative controls. It does not decide whether an authority truly owns a decision, whether a Claim is justified, whether a Contract is complete, or whether real Evidence is sufficient.

`verify_governance.py`, the manifest, and transition validator check bytes, adoption metadata, and lifecycle closure. None performs semantic acceptance.

## Consumer model

Review newly occupied paths before an upgrade. The installer stops before
writing if an incoming managed file would replace a different local file
outside the prior lock. Reconcile ownership in a separate local change and
repeat the dry run. `--allow-dirty-vendored` covers tracked edits only.

Consumers vendor an exact source commit and record preparation separately from local acceptance. Upstream movement cannot alter a consumer without a new consumer commit.

```json
{
  "source_repository": "mayf3/agent-development-governance",
  "source_commit": "<40-hex commit>",
  "distribution": "development-governance-v0",
  "version": "1.1.0",
  "adoption": {"status": "proposed | accepted"}
}
```

The distribution identifier remains stable for compatibility; exact source commit and version carry revision identity.

This candidate adds an optional [rule comparison](.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md#15-comparing-revisions-of-a-decision-rule) with independently pinned evidence. The [executable example](examples/rule-evolution/README.md) checks a frozen JSONL reader against a Lean model.

The published stable release is `v1.1.0`. The working candidate is `2.0.0-rc.16`; it is not a stable publication or consumer adoption. `rc.14` is the boundary protocol as of commit `e7663b4`; `rc.15` adds the repository scope protocol at `AGENT_REPOSITORY_SCOPE_V2` and adopts both declarations in this repository; `rc.16` adds the terminal `withdrawn` status for proposed Specs to the Spec format and the transition validator. This candidate retains proportional review, concrete stopping-gap diagnosis, scoped blockers, and one current delivery record. It also distributes the accepted `AGENT_MODEL_GUIDED_DEVELOPMENT_V1` practice through the self-contained grammar and existing change/review/conformance records. The major prerelease communicates the existing tightened structured-route input contract, not a rewrite of accepted Product Authority; the model-guidance addition introduces no new route schema or validator. Unchanged legacy routes still work; movement records and load-bearing-gap records need the additional diagnosis fields when resumed with this version. Historical records are not migrated. Consumers still pin an exact reviewed commit and complete their own local acceptance. `v1.0.0`, `v1.0.1`, `v1.0.2`, and `v1.0.3` remain immutable. `v1.0.1` contains the transition-validator preparation-state fix, `v1.0.2` closed the v1.0.1 publication-record gap, `v1.0.3` extends the transition validator to raw multi-generation successor chains and legacy historical records, and `v1.1.0` distributes the accepted `AGENT_MODEL_CONVERGENCE_V1` development obligation into the vendored grammar. `AGENT_OPERATIONAL_LAYER_V1` remains accepted but is not implemented by this release.

## Model-guided development

Use [decision examples](.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md#reasoning-about-a-decision)
to check an Agent's available information, the cost of optional clarification
and when a reserved decision belongs in a person's queue. The
[rc.9 example](docs/changes/DECISION_REVIEW.md) pairs a Git mode counterexample
with optional, machine-checked reasoning. The [rc.10 review](docs/changes/REPOSITORY_QUALITY.md)
extends it to incoming history. The [rc.11 handoff examples](docs/changes/CONSOLIDATION.md)
check whether a branch was reused and whether a retired writer can return
after recovery. These examples add no consumer dependency.

Source authority was accepted in [PR #24](https://github.com/mayf3/agent-development-governance/pull/24).
The current candidate also makes requirement-to-model, model-to-Lean, and model-to-code traceability explicit in the Change Brief and ordinary Agent read
path: assess each behavior change, reuse or repair a minimal model for critical
mechanisms, actively strengthen stable valuable properties, and check the model,
implementation mapping, and original outcome separately. Proof deferral keeps
responsibility and a trigger; accepted proof requirements and bounded-delivery
rules still apply. This is a continuing development practice, not a new platform
or a requirement to invent mathematical primitives.

The [shared method guide](https://github.com/mayf3/primitives/blob/c7161dc013214ed0d6efba48089465f8e41fdc31/MODEL_GUIDED_DEVELOPMENT.md)
is pinned to an immutable revision. The distributed rule works without fetching
the guide. Existing consumers read their adopted `.agents/README.md`; upstream
merge does not change their pinned distribution. The [current delivery record](docs/changes/MODEL_GUIDED_DEVELOPMENT.md)
separates source acceptance, distribution validation, and remaining adoption.

## Assumption evidence binding

The working candidate clarifies how existing premise evidence binds the declared
subject, actual probe inputs and object used; how runtime instance changes and
known revocation invalidate reuse inside a TTL; and how measurement limits and
UNKNOWN remain visible. It extends the existing conformance protocol and records
under accepted model-guided development Contracts. The [delivery record](docs/changes/ASSUMPTION_ASSURANCE.md)
tracks checks and independent-review status. This guidance does not implement
production probes, activate consumer gates or establish product acceptance.

## Practical references

[Replay a distribution change](docs/guides/DELIVERY_REPLAY.md) compares clean vendor runs, checks complete rollback and distinguishes a tested PR Head from its integration snapshot. These source-only diagnostics do not activate consumer policy or authorize a merge.

[Agent 项目治理对照与实测](docs/rationale/agent-governance/SOURCE_REVIEW.md)
explains the rc.7 entrypoint fixes and coverage checks. Existing consumer
indexes stay local. Inspect their actual workflow references before adoption.

The [artifact guide](.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md#when-a-claim-depends-on-a-delivered-artifact) covers
script replacement and evidence from source through actual launch. Existing
POSIX Python tools retain their ordinary permissions when replaced. New
scripts still support explicit `python3` invocation. No consumer is upgraded
by publishing this guidance.

[Evidence-led simplification and refactoring](docs/guides/EVIDENCE_LED_REFACTORING.md) provides optional discovery, bounded implementation, and integration recipes distilled from DeepSeek Harness and Hermes. Read the [pinned source comparison and transfer limits](docs/rationale/deepseek-hermes/SOURCE_REVIEW.md) for provenance and the [author scenarios](docs/rationale/deepseek-hermes/SCENARIO_REVIEW.md) for counterexamples. These are non-normative references, not newly accepted Contracts, automatically invoked Skills, or a distributed-policy release.
