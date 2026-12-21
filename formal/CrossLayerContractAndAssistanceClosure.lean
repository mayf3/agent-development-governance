/-
  CrossLayerContractAndAssistanceClosure.lean
  Module 11 of the Autonomous Multi-Agent Platform Formal Verification Suite.

  Proves:
  1. Unsatisfiable cross-layer transition schema: if the engine mandates a field that a
     strict template (`additionalProperties = false`) omits, no payload can satisfy both.
  2. Witness satisfiability: when every engine-required field is admitted by the template,
     a valid submission witness exists and passes both engine and template gates.
  3. Spec-to-runtime projection drift breaks watchdog liveness (e.g., live cron missing
     OWNER_PENDING or using a stale cockpit port even after template v3 is published).
  4. Non-self assistance & complete wait-state coverage (`OPEN`, `OWNER_PENDING`,
     `NEEDS_REVIEW`) prevents self-assistance deadlock and silent overnight stalls.
  5. Upstream-to-downstream handoff compatibility + external reference preflight.
  6. End-to-end cross-layer contract and assistance closure.

  Zero sorry, zero custom axioms. Lean 4.37.1 verified.
-/

namespace CrossLayerContractAndAssistanceClosure

/-- Cross-layer schema check for a workflow transition (e.g., `RETURN` edge). -/
structure TransitionContract where
  engineRequiredFieldsCount   : Nat
  templateAllowedEngineFields : Nat
  strictAdditionalPropsFalse  : Bool
  deriving Repr

/-- Whether a concrete payload can satisfy both engine v3 rules and template JSON Schema. -/
def hasSatisfyingWitness (c : TransitionContract) : Bool :=
  if c.strictAdditionalPropsFalse then
    decide (c.engineRequiredFieldsCount ≤ c.templateAllowedEngineFields)
  else
    true

/--
  Theorem 1 (Unsatisfiable Cross-Layer Schema Trap):
  When a template sets `additionalProperties = false` and allows strictly fewer engine-required
  fields than the engine mandates (`templateAllowedEngineFields < engineRequiredFieldsCount`),
  no payload can ever pass both validators (`hasSatisfyingWitness = false`, guaranteed HTTP 422).
-/
theorem unsatisfiable_return_schema_blocks_all_payloads
    (c : TransitionContract)
    (h_strict : c.strictAdditionalPropsFalse = true)
    (h_gap    : c.templateAllowedEngineFields < c.engineRequiredFieldsCount) :
    hasSatisfyingWitness c = false := by
  have hnot : ¬ (c.engineRequiredFieldsCount ≤ c.templateAllowedEngineFields) :=
    Nat.not_le_of_gt h_gap
  simp [hasSatisfyingWitness, h_strict, hnot]

/--
  Theorem 2 (Witness Satisfiability Guarantees Non-Empty Valid Payload Space):
  Whenever the template allows all engine-required fields
  (`engineRequiredFieldsCount ≤ templateAllowedEngineFields`), a valid witness exists.
-/
theorem witness_satisfiability_guarantees_transition
    (c : TransitionContract)
    (h_cov : c.engineRequiredFieldsCount ≤ c.templateAllowedEngineFields) :
    hasSatisfyingWitness c = true := by
  unfold hasSatisfyingWitness
  cases c.strictAdditionalPropsFalse <;> simp [h_cov]

/-- Waiting states that can hold an unfinished workflow or assistance case. -/
inductive WaitState where
  | openCase
  | ownerPending
  | needsReview
  deriving DecidableEq, Repr

/-- Live watchdog/cron projection compared against the authoritative template specification. -/
structure WatchdogProjection where
  coversOpen         : Bool
  coversOwnerPending : Bool
  coversNeedsReview  : Bool
  liveSinkPort       : Nat
  canonicalSinkPort  : Nat
  deriving Repr

/-- Whether the live cron projection actually covers a given wait state and reaches the real sink. -/
def liveCoversState (w : WatchdogProjection) (s : WaitState) : Bool :=
  let portOk := decide (w.liveSinkPort = w.canonicalSinkPort)
  match s with
  | .openCase     => w.coversOpen && portOk
  | .ownerPending => w.coversOwnerPending && portOk
  | .needsReview  => w.coversNeedsReview && portOk

/-- Full projection parity: all 3 wait states covered AND live sink port equals canonical port. -/
def hasProjectionParity (w : WatchdogProjection) : Bool :=
  w.coversOpen && w.coversOwnerPending && w.coversNeedsReview &&
  decide (w.liveSinkPort = w.canonicalSinkPort)

/--
  Theorem 3 (Spec-to-Runtime Projection Drift Breaks Liveness):
  If the live cron prompt omits `OWNER_PENDING` OR points to a stale port (`liveSinkPort ≠ canonicalSinkPort`),
  then `OWNER_PENDING` cases are silently missed (`liveCoversState w .ownerPending = false`).
-/
theorem spec_runtime_drift_breaks_liveness
    (w : WatchdogProjection)
    (h_drift : w.coversOwnerPending = false ∨ w.liveSinkPort ≠ w.canonicalSinkPort) :
    liveCoversState w .ownerPending = false := by
  unfold liveCoversState
  cases h_drift with
  | inl hmiss => simp [hmiss]
  | inr hport => simp [hport]

/--
  Theorem 4 (Projection Parity Guarantees Complete Wait-State Coverage):
  If `hasProjectionParity w = true`, then EVERY wait state (`OPEN`, `OWNER_PENDING`, `NEEDS_REVIEW`)
  is covered and routed to the canonical sink port.
-/
theorem projection_parity_preserves_liveness
    (w : WatchdogProjection)
    (h_par : hasProjectionParity w = true)
    (s : WaitState) :
    liveCoversState w s = true := by
  unfold hasProjectionParity at h_par
  cases h1 : w.coversOpen <;>
  cases h2 : w.coversOwnerPending <;>
  cases h3 : w.coversNeedsReview <;>
  by_cases hp : w.liveSinkPort = w.canonicalSinkPort <;>
  simp [h1, h2, h3, hp] at h_par
  cases s <;> simp [liveCoversState, h1, h2, h3, hp]

/-- Assistance escalation routing model: requester vs responder. -/
structure AssistanceRouting where
  requesterId           : Nat
  responderId           : Nat
  escalatesToHumanOnSla : Bool
  deriving Repr

/-- An assistance route is deadlock-free if responder ≠ requester OR SLA escalates to human. -/
def assistanceRouteLive (a : AssistanceRouting) : Bool :=
  decide (a.requesterId ≠ a.responderId) || a.escalatesToHumanOnSla

/--
  Theorem 5 (Self-Assistance Deadlocks Without Escalation; Disjoint Responder Resolves):
  (a) If `requesterId = responderId` and `escalatesToHumanOnSla = false`, `assistanceRouteLive = false`.
  (b) If `requesterId ≠ responderId`, `assistanceRouteLive = true` immediately.
-/
theorem self_assistance_deadlocks_and_disjoint_responder_resolves
    (a_self a_disj : AssistanceRouting)
    (h_self : a_self.requesterId = a_self.responderId)
    (h_noesc : a_self.escalatesToHumanOnSla = false)
    (h_disj : a_disj.requesterId ≠ a_disj.responderId) :
    assistanceRouteLive a_self = false ∧ assistanceRouteLive a_disj = true := by
  exact ⟨by simp [assistanceRouteLive, h_self, h_noesc],
         by simp [assistanceRouteLive, h_disj]⟩

/-- Producer-consumer handoff & external reference preflight (prevents INCOMPLETE & definition_not_found). -/
structure HandoffPreflight where
  downstreamRequiredFields : Nat
  upstreamProvidedFields   : Nat
  externalRefsVerified     : Bool
  deriving Repr

def handoffAdmitted (h : HandoffPreflight) : Bool :=
  decide (h.downstreamRequiredFields ≤ h.upstreamProvidedFields) && h.externalRefsVerified

/--
  Theorem 6 (End-to-End Cross-Layer Contract & Assistance Closure):
  Combining:
  (1) Transition witness satisfiability (`engineRequired ≤ templateAllowed`),
  (2) Spec-to-runtime watchdog projection parity (`OPEN` + `OWNER_PENDING` + `NEEDS_REVIEW` + canonical port),
  (3) Deadlock-free assistance routing (disjoint responder or human SLA escalation), and
  (4) Producer-consumer handoff + external reference preflight
  simultaneously guarantees zero 422 dead-ends, 100% wait-state coverage, deadlock-free assistance,
  and valid downstream handoffs.
-/
theorem cross_layer_closure_all_four_layers
    (c : TransitionContract)
    (w : WatchdogProjection)
    (a : AssistanceRouting)
    (h : HandoffPreflight)
    (s : WaitState)
    (hc : c.engineRequiredFieldsCount ≤ c.templateAllowedEngineFields)
    (hw : hasProjectionParity w = true)
    (ha : a.requesterId ≠ a.responderId ∨ a.escalatesToHumanOnSla = true)
    (hh_f : h.downstreamRequiredFields ≤ h.upstreamProvidedFields)
    (hh_r : h.externalRefsVerified = true) :
    hasSatisfyingWitness c = true ∧
    liveCoversState w s = true ∧
    assistanceRouteLive a = true ∧
    handoffAdmitted h = true := by
  refine ⟨witness_satisfiability_guarantees_transition c hc,
          projection_parity_preserves_liveness w hw s, ?_, ?_⟩
  · cases ha with
    | inl hne => simp [assistanceRouteLive, hne]
    | inr hesc => simp [assistanceRouteLive, hesc]
  · simp [handoffAdmitted, hh_f, hh_r]

end CrossLayerContractAndAssistanceClosure
