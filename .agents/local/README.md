# Repository-local governance

This file belongs only to `mayf3/agent-development-governance`. It is not part of the reusable consumer distribution.

## Repository purpose

Publish immutable, versioned governance distributions that consuming repositories may explicitly adopt at an exact commit.

## Repository scope

The closed-world charter of this repository is `.agents/local/repository-scope.json` under the
[scope protocol](../protocol/REPOSITORY_SCOPE_V1.md): nine responsibilities, eight scope roots,
and the reviewed legacy debt. Run `python3 -B .agents/tools/check_repository_scope.py . --require-scope`
before merging. The legacy list holds the layer-2/3 material this repository accumulated before the
charter existed (business workflow templates, CTO workbench orders, HR change requests,
instance-bound configuration and scripts). It is debt, not permission:
nothing may be added under those paths, and each entry leaves when its content moves to the
owning repository. New material needs a declared responsibility first.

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
