/-
  Module 15: CrossLayerContractTotalityAndLedgerSafety.lean
  Formally models and proves the exact root-cause fixes discovered in the
  2026-12-22 full platform X-ray audit:

    1. Cross-Layer Contract Totality (E_out ⊆ E_in):
       - Proves why the legacy `responsibility-kernel.js` guard (accepting only
         `open_durable_reconciliation_no_redispatch` + `effect_unknown`) provably
         rejects Module 14's budget-exhausted `trusted_not_executed_terminal`
         escalations, creating the live `WARN module14 arbiter registration deferred`
         livelock.
       - Proves that the patched cross-layer guard is total over all valid
         Module 14 arbiter emissions (E_out ⊆ E_in), strictly blocks pre-budget
         trusted attempts (retriesUsed < maxRetries), and strictly rejects
         already-terminal instances (eliminating `wpb responsibility register noop`).

    2. Lossless Ledger Compaction Safety (`attempts.jsonl` 425 MB -> hot set):
       - Proves that compacting the hot ledger by archiving all records and
         retaining all non-terminal records preserves 100% of active in-flight
         work (`compaction_preserves_every_active_record`), eliminates 100% of
         terminal-instance recheck storms (`compaction_eliminates_all_terminal_records`),
         and strictly shrinks the hot working set whenever terminal records exist.

    3. Zero Deferred-Arbiter Livelock (Joint End-to-End Progress):
       - Proves that under the patched cross-layer guard, every valid Module 14
         arbiter escalation transitions immediately to `arbiterRegistered` with
         `deferredWarn = false`.
-/

namespace CrossLayerContractTotalityAndLedgerSafety

/-! ## Part 1: Cross-Layer Contract Totality (Module 14 -> responsibility-kernel.js) -/

/-- Action vocabulary mirrored 1:1 from `responsibility-kernel.js` + Module 14. -/
inductive ReentryAction where
  | open_durable_reconciliation_no_redispatch
  | trusted_not_executed_terminal
  | redispatch_original_key
  | fetch_original_result_zero_new_prompt
  | save_wait_responsibility
  | close_original_ac
  deriving Repr, DecidableEq

/-- Effect evidence vocabulary mirrored 1:1 from `responsibility-kernel.js`. -/
inductive EffectEvidence where
  | effect_unknown
  | trusted_not_executed
  | effect_observed
  | missing_precondition_or_auth
  deriving Repr, DecidableEq

/-- Cross-layer escalation payload sent from Module 14 engine to responsibility guard. -/
structure EscalationEvent where
  action             : ReentryAction
  evidence           : EffectEvidence
  retriesUsed        : Nat
  maxRetries         : Nat
  isTerminalInstance : Bool
  deriving Repr, DecidableEq

/-- Exact set E_out of arbiter-registration events emitted by Module 14 (non-terminal). -/
def module14EmitsArbiterReg (ev : EscalationEvent) : Bool :=
  if ev.isTerminalInstance then
    false
  else
    match ev.action, ev.evidence with
    | .open_durable_reconciliation_no_redispatch, .effect_unknown => true
    | .trusted_not_executed_terminal, .trusted_not_executed => decide (ev.maxRetries ≤ ev.retriesUsed)
    | _, _ => false

/-- Legacy `responsibility-kernel.js` L81-86 guard (pre-fix). -/
def oldResponsibilityGuard (ev : EscalationEvent) : Bool :=
  match ev.action, ev.evidence with
  | .open_durable_reconciliation_no_redispatch, .effect_unknown => true
  | _, _ => false

/-- Patched `responsibility-kernel.js` guard (post-fix):
    - Rejects already-terminal instances (stops `wpb responsibility register noop` storm).
    - Accepts `open_durable_reconciliation_no_redispatch` with `effect_unknown`.
    - Accepts `trusted_not_executed_terminal` with `trusted_not_executed` ONLY when
      retry budget is exhausted (`retriesUsed ≥ maxRetries`). -/
def patchedResponsibilityGuard (ev : EscalationEvent) : Bool :=
  if ev.isTerminalInstance then
    false
  else
    match ev.action, ev.evidence with
    | .open_durable_reconciliation_no_redispatch, .effect_unknown => true
    | .trusted_not_executed_terminal, .trusted_not_executed => decide (ev.maxRetries ≤ ev.retriesUsed)
    | _, _ => false

/-- Theorem 1: The legacy guard provably violates cross-layer totality (reproduces live bug). -/
theorem old_guard_rejects_exhausted_trusted (maxRetries : Nat) :
    let ev : EscalationEvent := {
      action := .trusted_not_executed_terminal,
      evidence := .trusted_not_executed,
      retriesUsed := maxRetries,
      maxRetries := maxRetries,
      isTerminalInstance := false
    }
    module14EmitsArbiterReg ev = true ∧ oldResponsibilityGuard ev = false := by
  simp [module14EmitsArbiterReg, oldResponsibilityGuard]

/-- Theorem 2: Patched guard satisfies cross-layer contract totality (E_out ⊆ E_in). -/
theorem patched_guard_is_total_over_module14 (ev : EscalationEvent) :
    module14EmitsArbiterReg ev = true → patchedResponsibilityGuard ev = true := by
  intro h
  simpa [module14EmitsArbiterReg, patchedResponsibilityGuard] using h

/-- Theorem 3a: Patched guard strictly blocks pre-budget trusted attempts from arbiter registration. -/
theorem patched_guard_blocks_prebudget_trusted
    (ev : EscalationEvent)
    (hAct : ev.action = .trusted_not_executed_terminal)
    (hUnder : ev.retriesUsed < ev.maxRetries) :
    patchedResponsibilityGuard ev = false := by
  cases ev with
  | mk act evid r m term =>
    simp only at hAct hUnder
    subst hAct
    cases term with
    | true => simp [patchedResponsibilityGuard]
    | false =>
      cases evid <;> simp [patchedResponsibilityGuard]
      omega

/-- Theorem 3b: Patched guard strictly rejects already-terminal instances (zero noop storm). -/
theorem patched_guard_rejects_terminal_instances
    (ev : EscalationEvent) (hTerm : ev.isTerminalInstance = true) :
    patchedResponsibilityGuard ev = false := by
  simp [patchedResponsibilityGuard, hTerm]

/-! ## Part 2: Lossless Ledger Compaction Safety (`attempts.jsonl`) -/

/-- Minimal record projection from `attempts.jsonl`. -/
structure LedgerRecord where
  instanceId : Nat
  visitId    : Nat
  seq        : Nat
  isTerminal : Bool
  deriving Repr, DecidableEq

/-- Hot-ledger compaction retains all non-terminal records after lossless archival of `L`. -/
def compactLedger (L : List LedgerRecord) : List LedgerRecord :=
  L.filter (fun r => !r.isTerminal)

/-- Theorem 4: Compaction preserves 100% of active (non-terminal) records. -/
theorem compaction_preserves_every_active_record
    (L : List LedgerRecord) (r : LedgerRecord)
    (hIn : r ∈ L) (hActive : r.isTerminal = false) :
    r ∈ compactLedger L := by
  simp [compactLedger, List.mem_filter, hIn, hActive]

/-- Theorem 5: Compaction eliminates 100% of terminal instances from the hot scan set. -/
theorem compaction_eliminates_all_terminal_records
    (L : List LedgerRecord) (r : LedgerRecord)
    (hIn : r ∈ compactLedger L) :
    r.isTerminal = false := by
  simp [compactLedger, List.mem_filter] at hIn
  exact hIn.2

/-- Theorem 6: Whenever at least one terminal record exists, compaction strictly shrinks the ledger. -/
theorem compaction_strictly_shrinks_when_terminal_exists
    (L : List LedgerRecord) (t : LedgerRecord)
    (hIn : t ∈ L) (hTerm : t.isTerminal = true) :
    (compactLedger L).length < L.length := by
  induction L with
  | nil => cases hIn
  | cons hd tl ih =>
    simp only [compactLedger, List.filter_cons, List.length_cons]
    cases hIn with
    | head =>
      simp only [hTerm, Bool.not_true, Bool.false_eq_true, ↓reduceIte]
      have hLe : (tl.filter (fun r => !r.isTerminal)).length ≤ tl.length :=
        List.length_filter_le _ _
      omega
    | tail _ hTail =>
      have hSub := ih hTail
      simp only [compactLedger] at hSub
      cases hHd : hd.isTerminal with
      | true =>
        simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
        omega
      | false =>
        simp only [Bool.not_false, ↓reduceIte, List.length_cons]
        omega

/-! ## Part 3: Joint End-to-End Arbiter Registration Progress (Zero Deferred Livelock) -/

inductive RegistrationOutcome where
  | arbiterRegistered
  | deferredWarnLivelock
  | ignoredNoop
  deriving Repr, DecidableEq

/-- Joint step combining Module 14 arbiter emission with a downstream guard. -/
def jointRegisterStep (guard : EscalationEvent → Bool) (ev : EscalationEvent) : RegistrationOutcome :=
  if module14EmitsArbiterReg ev then
    if guard ev then .arbiterRegistered else .deferredWarnLivelock
  else
    .ignoredNoop

/-- Theorem 7: Under the patched guard, NO valid Module 14 escalation can ever enter `deferredWarnLivelock`. -/
theorem no_deferred_livelock_under_patched_guard (ev : EscalationEvent) :
    jointRegisterStep patchedResponsibilityGuard ev ≠ .deferredWarnLivelock := by
  unfold jointRegisterStep
  cases hEmit : module14EmitsArbiterReg ev with
  | false => simp
  | true =>
    have hAcc : patchedResponsibilityGuard ev = true :=
      patched_guard_is_total_over_module14 ev hEmit
    simp [hAcc]

#print axioms old_guard_rejects_exhausted_trusted
#print axioms patched_guard_is_total_over_module14
#print axioms patched_guard_blocks_prebudget_trusted
#print axioms patched_guard_rejects_terminal_instances
#print axioms compaction_preserves_every_active_record
#print axioms compaction_eliminates_all_terminal_records
#print axioms compaction_strictly_shrinks_when_terminal_exists
#print axioms no_deferred_livelock_under_patched_guard

end CrossLayerContractTotalityAndLedgerSafety
