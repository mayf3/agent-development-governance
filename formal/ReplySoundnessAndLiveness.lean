/-
Module 24: ReplySoundnessAndLiveness
Formalizes Proof-Carrying Reply soundness, anti-silent-deadlock liveness, and epistemic
monotonicity for task-card and assistant conversations in `personal`.

Core invariants (Lean 4.19 pure core, 0 unproven obligations, 0 custom axioms):
  1. Effect Soundness: a `readOnly` session can NEVER make an unbacked future-action promise.
  2. Anti-Deadlock Liveness: a `readOnly` session can NEVER claim ball ownership (`system id`)
     or tell the user "nothing to do, wait for assistant".
  3. Directive Escalation: when a `readOnly` session receives a user `directive` (progress
     report / next-step push / assignment), the ONLY valid reply keeps ball ownership on `user`
     and attaches an explicit escalation action (e.g. handoff to `svc-workflow`).
  4. Epistemic Monotonicity: any cited fact timestamp MUST be `>= latestVerifiedTs`; stale
     historical versions (e.g. outdated APK version) cannot override fresher verified state.
  5. Witnessed Dispatch Non-Vacuity: a real `dispatch` run holding a verified `svc-workflow`
     witness ID MAY legitimately take `system id` ball ownership and promise queued execution.
-/

namespace ReplySoundnessAndLiveness

inductive Capability where
  | readOnly
  | proposeOnly
  | dispatch
  | commit
  deriving DecidableEq, Repr

inductive UserIntent where
  | query
  | directive
  deriving DecidableEq, Repr

inductive BallOwner where
  | user
  | system (witnessId : Nat)
  deriving DecidableEq, Repr

structure RunState where
  cap              : Capability
  writeWitness     : Option Nat
  h_readonly       : cap = Capability.readOnly → writeWitness = none
  latestVerifiedTs : Nat

structure Reply where
  ball            : BallOwner
  claimsFutureAct : Bool
  hasEscalation   : Bool
  citedFactTs     : Option Nat
  deriving DecidableEq, Repr

/-- Deterministic gateway reply gate predicate. -/
def ValidReply (s : RunState) (intent : UserIntent) (r : Reply) : Prop :=
  (r.claimsFutureAct = true → s.writeWitness.isSome = true) ∧
  (∀ id, r.ball = BallOwner.system id → s.writeWitness = some id) ∧
  (intent = UserIntent.directive ∧ s.writeWitness = none →
      r.ball = BallOwner.user ∧ r.hasEscalation = true) ∧
  (∀ ts, r.citedFactTs = some ts → s.latestVerifiedTs ≤ ts)

/-- Theorem 1 (Effect Soundness):
    A `readOnly` run can never legally emit a reply claiming future system execution. -/
theorem readonly_no_unbacked_promise
    (s : RunState) (intent : UserIntent) (r : Reply)
    (hro : s.cap = Capability.readOnly)
    (hval : ValidReply s intent r) :
    r.claimsFutureAct = false := by
  cases h : r.claimsFutureAct with
  | false => rfl
  | true =>
    have hsome := hval.1 h
    have hnone := s.h_readonly hro
    rw [hnone] at hsome
    simp at hsome

/-- Theorem 2 (Anti-Silent-Deadlock Liveness):
    A `readOnly` run can never claim `system` ball ownership. -/
theorem readonly_never_takes_ball
    (s : RunState) (intent : UserIntent) (r : Reply)
    (hro : s.cap = Capability.readOnly)
    (hval : ValidReply s intent r) :
    r.ball = BallOwner.user := by
  cases hb : r.ball with
  | user => rfl
  | system id =>
    have hsome := hval.2.1 id hb
    have hnone := s.h_readonly hro
    rw [hnone] at hsome
    simp at hsome

/-- Theorem 3 (Directive Escalation Liveness):
    When a `readOnly` run receives a `directive`, it must keep ball ownership on `user`
    and provide an explicit escalation path. -/
theorem readonly_directive_must_escalate
    (s : RunState) (r : Reply)
    (hro : s.cap = Capability.readOnly)
    (hval : ValidReply s UserIntent.directive r) :
    r.ball = BallOwner.user ∧ r.hasEscalation = true :=
  hval.2.2.1 ⟨rfl, s.h_readonly hro⟩

/-- Theorem 4 (Epistemic Monotonicity):
    No valid reply may cite a fact timestamp strictly older than `latestVerifiedTs`. -/
theorem no_stale_fact_citation
    (s : RunState) (intent : UserIntent) (r : Reply) (ts : Nat)
    (hval : ValidReply s intent r)
    (hcite : r.citedFactTs = some ts) :
    ¬ (ts < s.latestVerifiedTs) := by
  have hge := hval.2.2.2 ts hcite
  exact Nat.not_lt_of_ge hge

/-- Theorem 5 (Witnessed Dispatch Permitted):
    A `dispatch` run backed by a real `writeWitness = some id` can legitimately claim
    `system id` ball ownership and future execution with a fresh fact citation. -/
theorem witnessed_dispatch_may_take_ball
    (id latestTs : Nat)
    (intent : UserIntent) :
    let s : RunState := {
      cap := Capability.dispatch
      writeWitness := some id
      h_readonly := by intro h; cases h
      latestVerifiedTs := latestTs
    }
    let r : Reply := {
      ball := BallOwner.system id
      claimsFutureAct := true
      hasEscalation := false
      citedFactTs := some latestTs
    }
    ValidReply s intent r := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro _; rfl
  · intro id' hid; cases hid; rfl
  · intro h; cases h.2
  · intro ts hts; cases hts; exact Nat.le_refl latestTs

end ReplySoundnessAndLiveness
