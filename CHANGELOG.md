# Changelog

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
