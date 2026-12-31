---
spec_id: AGENT_WORKFLOW_CONFORMANCE_M4_V1
status: withdrawn
spec_kind: implementation
authority_level: governing_spec
implementation_authority: contracts
scope:
  - agent-development-governance
  - reusable-agent-workflows
governed_by:
  - AGENT_DEVELOPMENT_GOVERNANCE_V1
  - AGENT_MODEL_GUIDED_DEVELOPMENT_V1
external_authorities: []
supersedes: []
---

# Agent Workflow Conformance M4 V1

**Status: implementation guidance extending [AGENT_DEVELOPMENT_GOVERNANCE_V1](./AGENT_DEVELOPMENT_GOVERNANCE_V1.md) and the [Model-Code Conformance V1 protocol](../../.agents/protocol/MODEL_CODE_CONFORMANCE_V1.md).**
Additive profile for multi-workflow agent operations. It creates no new approval
axis and no competing system; conformance evidence continues to use
`conformance-receipt.schema.json` and `validate_conformance_record.py`.

## 1. Four asset layers and referee/player physical isolation

| Layer | Content | Write rule |
|---|---|---|
| L1 | Formal referee repo (`mayf3/primitives`: Lean models, theorems, counterexamples) | Only independent review may write; executors read via pinned SHA |
| L2 | Generic primitives and shared tooling | Versioned; consumers pin exact revisions |
| L3 | Business Workspaces (per-agent group workspaces) | Autonomous within declared responsibility; no direct writes to L1/L4 |
| L4 | Controlled deployment and runtime state | Mutated only through official APIs; no direct state-store writes |

The party executing work (player) must never hold write access to the referee
layer (L1) or to the runtime state store (L4) outside official APIs. Evidence
produced by a player is input to the referee, never self-accepted.

## 2. Workspace autonomy and anti-zombie registry

Each business Workspace maintains a `registry.json` declaring: tracked
entities and their lifecycle states, per-state TTLs, forbidden phrases and
responsibility boundaries. A registry entry whose TTL expired or whose owner
changed without a transition record is a zombie and must be quarantined or
archived, never silently re-dispatched.

## 3. Risk grading R0–R3 and admission

| Grade | Scope | Admission |
|---|---|---|
| R0 | Read-only observation | No gate; keep receipts |
| R1 | Local reversible autonomy | Declared in Workspace registry; reversible within the run |
| R2 | External irreversible operations | Single-run authorization + breaker + lock + platform-level receipt |
| R3 | Infrastructure, escalation, schedule changes, new ports | Five-line independent decision package + rollback snapshot before execution |

## 4. M4 cross-workspace delivery and self-healing evidence chain

A workflow definition that hands artifacts across agent workspaces must declare
a `workflow-conformance-m4/v1` document (schema
`.agents/schemas/workflow-conformance-m4.schema.json`, validator
`.agents/tools/validate_workflow_conformance_m4.py`) binding:

- `requirement_id` and implementation revision;
- the Lean formal baseline: `mayf3/primitives` main SHA, the bound module and
  theorems (`ZeroOpsMerge.ReflexiveAutonomy`: SafeTriage triage, edge
  epistemic soundness, referee monotonicity, bounded completion), and the
  transitive-axiom audit result;
- isolation / dual-specimen differential receipts for every evidence-producing
  edge; and an explicit honest-boundary statement: the Lean model validates
  the abstract bilevel state machine only; runtime extraction is not proven.

Changing the Lean baseline (new `mayf3/primitives` main) or the implementation
revision automatically invalidates existing declarations until re-bound
(`--expected-primitives-sha` / `--expected-implementation-sha`).

## 5. Three hard admission rules (incident d91c8692)

1. **No null schemas on evidence edges.** A transition whose effect produces
   or consumes business evidence MUST declare a non-null, non-empty
   `submission_schema`. An empty advance that returned HTTP 200 with
   `submissionId: null` is the canonical counterexample.
2. **Review/acceptance nodes MUST declare a RETURN edge** back to their
   producer. Rejecting stale work without a return path strands the verifier
   in `OWNER_PENDING` and is a definition defect, not a reviewer failure.
3. **No execution-bias hints on evidence-producing nodes.** Trigger
   `executorHints` must not instruct the assignee to execute immediately and
   skip evidence collection (`直接 workflow_execute`-style phrasing).

Violations are mechanical FAILs of the declaration (validator codes
`EVIDENCE_EDGE_NULL_SCHEMA`, `MISSING_RETURN_EDGE`, `HINT_BIAS`), distinct
from and additional to the runtime's own admission checks.
