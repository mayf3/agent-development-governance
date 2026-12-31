# Repository-local governance

This file belongs only to `mayf3/agent-development-governance`. It is not part of the reusable consumer distribution.

## Repository purpose

Publish immutable, versioned governance distributions that consuming repositories may explicitly adopt at an exact commit. The repository carries the distribution and the formal models of its own rules, and nothing else.

## Repository scope

The closed-world charter of this repository is `.agents/local/repository-scope.json` under the
[scope protocol](../protocol/REPOSITORY_SCOPE_V1.md): six responsibilities, five scope roots
and no legacy entries. Run `python3 -B .agents/tools/check_repository_scope.py . --require-scope`
before merging. New material needs a declared responsibility first; a later change that
cannot assign one may register a legacy entry, and the ratchet against the base reports it.

The charter names what this repository is for — the governance distribution and the formal
models of its own rules. Everything else it had accumulated has left:

- **Platform implementation** (74 entries): gate and operations scripts, mechanism models,
  their design specs, the shared workbench bridge, the archived workflow definitions and the
  M4 conformance record, with `SPEC_GAP_LEDGER.json`, the 19 test modules that read them and
  the progress model that imports a platform model. They live in `mayf3/agent-control`
  (`tools/governance/README.md` there; mayf3/agent-control#1403).
- **Business packets** (15 entries): the remaining workflow templates, CTO workbench orders,
  HR change requests and the instance-bound files, under that repository's `docs/factory/`.
- The 34 business artifacts of the first placement went to their owning repositories (#48).

Every loose `docs/` file is in a home; the root holds entrypoints only; no tracked file
carries a personal home path (sanitized records keep `~` or a `<user>` placeholder).

## Repository boundary

`.agents/local/repository-boundary.json` declares this repository at layer 0 under the
[boundary protocol](../protocol/REPOSITORY_BOUNDARY_V1.md). Run
`python3 -B .agents/tools/check_repository_boundary.py . --require-boundary` before merging.
The trusted PR workflow compares the two-parent integration against the exact
base using its checkers. Candidate tests run separately. The push job repeats
both comparisons after integration. The forbidden patterns are the
binding forms this repository must never carry: a personal home path (macOS, Linux or
Windows form), a bound address,
an instance identity, and the business artifact directories that left. The ratchet holds
two entries: the `OBS-RS-004` lines of the scope Specs (V1, now superseded, and V2) name the business
template directory they probed. Accepted authority is immutable, so those lines stay; any
other occurrence is a `BOUNDARY_VIOLATION`. The declaration was first written on a trusted
copy of `main` with an empty ledger, inventoried, reviewed item by item, and only then
registered.

## Current authority state

```text
BOOTSTRAP_SPEC = AGENT_DEVELOPMENT_GOVERNANCE_BOOTSTRAP_V0
BOOTSTRAP_SPEC_STATUS = superseded
BOOTSTRAP_EXCEPTION = closed_after_acceptance
GOVERNANCE_V1_SPEC = AGENT_DEVELOPMENT_GOVERNANCE_V1
GOVERNANCE_V1_SPEC_STATUS = accepted
GOVERNANCE_V1_ACTIVE_ON_MAIN = yes
OPERATIONAL_LAYER_SPEC = AGENT_OPERATIONAL_LAYER_V1
OPERATIONAL_LAYER_SPEC_STATUS = accepted
OPERATIONAL_LAYER_ACTIVE_ON_MAIN = yes
OPERATIONAL_LAYER_IMPLEMENTATION = not_started
ACCEPTANCE_ACTOR = mayf3 or another explicitly authorized maintainer
CONTROLLED_OPERATION_MANDATE_ACTOR = mayf3 or another explicitly authorized operator
```

A source-repository implementation PR may implement accepted Governance V1 only within its Contracts. It does not automatically authorize consumer product changes, production writes, permissions, credentials, deployment, or Operational Layer implementation.

Release status has one current entrypoint: `README.md` (Current status); `VERSION` identifies the working distribution candidate. Historical release notes and acceptance-time Spec observations are not live status declarations.

## Local precedence

```text
Explicit repository-owner direction
> accepted local Product Direction / Architecture authority
> accepted local governing Specs
> valid one-operation Execution Mandate
> repository files, tests, tooling, and runtime observations
```

An Execution Mandate constrains one operation only. It cannot weaken or replace accepted Product Authority.

## Release constraints

- A draft version must not be represented as a stable release.
- Release tags are immutable; changed normative meaning requires a new version.
- Consumer updates pin an exact commit and use a local docs-only adoption PR.
- `distribution/manifest.json` must match all distributed files.
- Integrity and route-consistency tools must not claim semantic acceptance.
