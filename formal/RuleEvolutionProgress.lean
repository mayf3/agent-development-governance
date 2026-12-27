import WorkflowPlatformTotalityAndLifecycle

/-!
A check on the scope of Module 19's local decrease result (CTR-MGD-005).
Replay from the repository root with python3 -IB tests/test_rule_evolution_progress.py.

This example follows one visit under one custodian. Each row is the next
logical tick, including a wait or an interruption. The source must supply
a complete ordered history, stable visit identity, persistent credits and a
truthful authenticated acknowledgement. Missing ticks and forged receipts
are outside this model. The window is a service assumption in ticks.

The ranking argument specializes the idea in AgentWorkflow.Progress
(primitives 6eb0f30e408d33959f35c62a4aecf88c6f68b447). That model counts
completed macro steps toward original acceptance. Here we instead check
individual ticks up to a terminal visit or the first accepted transfer.
No conclusion about the next custodian, wall time or business success follows.
-/

namespace RuleEvolutionProgress
open WorkflowPlatformTotality

def alternating (n : Nat) : VisitState :=
  if n % 2 = 0 then .ownerPending true else .escalated true

/-- Even infinitely many proper progress steps do not suffice when a takeover
can undo each one for free. Both operations are from the imported model. -/
theorem composed_can_cycle : ∃ ρ : Nat → VisitState, ρ 0 = .ownerPending true ∧
    ∀ n, VisitWellFormed (ρ n) ∧ isTerminal (ρ n) = false ∧
      (ρ (n+1) = stepProgress (ρ n) ∨ ρ (n+1) = stepTakeover (ρ n)) := by
  refine ⟨alternating, rfl, ?_⟩
  intro n
  by_cases h : n % 2 = 0
  · have h' : (n+1) % 2 ≠ 0 := by omega
    simp only [alternating, ite_eq_left h, ite_eq_right h']
    exact ⟨rfl, rfl, Or.inl rfl⟩
  · have h' : (n+1) % 2 = 0 := by omega
    simp only [alternating, ite_eq_right h, ite_eq_left h']
    exact ⟨rfl, rfl, Or.inr rfl⟩

structure Contract where
  ticket : Nat
  owner : Nat
  window : Nat

structure Point where
  visit : VisitState
  credits : Nat
  age : Nat
  receiver : Option Nat
  deriving DecidableEq, Repr

inductive Action where
  | wait
  | interrupt
  | advance
  | takeover
  | handoff (ticket sender recipient : Nat) (acknowledged : Bool)
  deriving Repr

def Valid (c : Contract) (s : Point) : Prop :=
  VisitWellFormed s.visit ∧ s.age < c.window

def Boundary (s : Point) : Prop :=
  isTerminal s.visit = true ∨ s.receiver ≠ none

/-- An interruption consumes a tick. It cannot reset the age or refill the
takeover budget. An acknowledged handoff preserves the outstanding visit. -/
def Allowed (c : Contract) (s : Point) (a : Action) (t : Point) : Prop :=
  Valid c s ∧ Valid c t ∧ isTerminal s.visit = false ∧ s.receiver = none ∧
  match a with
  | .wait | .interrupt => t = { s with age := s.age + 1 }
  | .advance => t.visit = stepProgress s.visit ∧ t.credits ≤ s.credits ∧
      t.age = 0 ∧ t.receiver = none
  | .takeover => t.visit = stepTakeover s.visit ∧ t.credits < s.credits ∧
      t.age = 0 ∧ t.receiver = none
  | .handoff ticket sender recipient ack =>
      ticket = c.ticket ∧ sender = c.owner ∧ recipient ≠ sender ∧ ack = true ∧
      t = { s with receiver := some recipient, age := 0 }

local instance (v : VisitState) : Decidable (VisitWellFormed v) := by
  cases v <;> unfold VisitWellFormed <;> infer_instance

local instance (c : Contract) (s : Point) : Decidable (Valid c s) := by
  unfold Valid
  infer_instance

local instance (c : Contract) (s : Point) (a : Action) (t : Point) :
    Decidable (Allowed c s a t) := by
  cases a <;> unfold Allowed <;> infer_instance

def work (s : Point) : Nat :=
  if s.receiver = none then 2 * s.credits + progressRank s.visit else 0

def remaining (c : Contract) (s : Point) : Nat :=
  work s * c.window - s.age

private theorem active_positive (s : Point) (live : isTerminal s.visit = false)
    (owned : s.receiver = none) : 0 < work s := by
  have pos : 0 < progressRank s.visit := by
    cases e : s.visit <;> simp [e, isTerminal, progressRank] at *
  simp only [work, ite_eq_left owned]
  omega

private theorem lower_work (c : Contract) (s t : Point)
    (age : s.age < c.window) (less : work t < work s) :
    remaining c t < remaining c s := by
  have h := Nat.mul_le_mul_right c.window less
  rw [Nat.succ_mul] at h
  unfold remaining
  omega

/-- A takeover raises the visit rank by at most one, so charging two units
per credit makes every service tick decrease the combined potential. -/
theorem step_decreases {c : Contract} {s t : Point} {a : Action}
    (ok : Allowed c s a t) : remaining c t < remaining c s := by
  obtain ⟨⟨wf, age⟩, _, live, owned, action⟩ := ok
  have pos := active_positive s live owned
  have h := Nat.mul_le_mul_right c.window pos
  rw [Nat.one_mul] at h
  cases a with
  | wait | interrupt =>
    change t = { s with age := s.age + 1 } at action
    rw [action]
    change work s * c.window - (s.age + 1) < work s * c.window - s.age
    omega
  | advance =>
    obtain ⟨step, budget, _, same⟩ := action
    apply lower_work c s t age
    simp only [work, ite_eq_left owned, ite_eq_left same, step]
    have := every_well_formed_non_terminal_strictly_advances s.visit live wf
    omega
  | takeover =>
    obtain ⟨step, budget, _, same⟩ := action
    apply lower_work c s t age
    have positive : 0 < progressRank s.visit := by
      cases e : s.visit <;> simp [e, isTerminal, progressRank] at *
    have reset : progressRank (stepTakeover s.visit) = 2 := by
      simp [stepTakeover, live, progressRank]
    simp only [work, ite_eq_left owned, ite_eq_left same, step, reset]
    omega
  | handoff ticket sender recipient ack =>
    obtain ⟨_, _, _, _, next⟩ := action
    apply lower_work c s t age
    rw [next]
    simpa [work, owned] using pos

/-- The service assumption is local to each tick before the first boundary.
It supplies neither a decrease premise nor the desired exit as a premise. -/
theorem budgeted_exit (c : Contract) (s : Nat → Point) (a : Nat → Action)
    (service : ∀ i, ¬ Boundary (s i) → Allowed c (s i) (a i) (s (i+1))) :
    ∃ i ≤ (2 * (s 0).credits + progressRank (s 0).visit) * c.window,
      Boundary (s i) := by
  have bound (n : Nat) : ∀ i, remaining c (s i) ≤ n →
      ∃ j ≤ i + n, Boundary (s j) := by
    induction n with
    | zero =>
      intro i le
      by_cases done : Boundary (s i)
      · exact ⟨i, by omega, done⟩
      · have := step_decreases (service i done)
        omega
    | succ n ih =>
      intro i le
      by_cases done : Boundary (s i)
      · exact ⟨i, by omega, done⟩
      · have := step_decreases (service i done)
        obtain ⟨j, hj, term⟩ := ih (i+1) (by omega)
        exact ⟨j, by omega, term⟩
  have h := bound ((2 * (s 0).credits + progressRank (s 0).visit) * c.window) 0
  rw [Nat.zero_add] at h
  apply h
  unfold remaining work
  split <;> simp

/-- Replay uses the very same relation as the theorem. Every intermediate
observation is checked, including the last one, without padding the trace. -/
def replay (c : Contract) (s : Point) : List (Action × Point) → Option Point
  | [] => if Valid c s then some s else none
  | (a,t) :: rest => if Allowed c s a t then replay c t rest else none

theorem replay_bound {c : Contract} {s t : Point} {rows : List (Action × Point)}
    (ok : replay c s rows = some t) :
    Valid c t ∧ rows.length + remaining c t ≤ remaining c s := by
  induction rows generalizing s with
  | nil =>
    simp only [replay] at ok
    split at ok
    · rename_i valid
      cases ok
      exact ⟨valid, by simp⟩
    · contradiction
  | cons row rows ih =>
    obtain ⟨a,u⟩ := row
    simp only [replay] at ok
    split at ok
    · rename_i allowed
      have := step_decreases allowed
      obtain ⟨valid, le⟩ := ih ok
      exact ⟨valid, by simp only [List.length_cons]; omega⟩
    · contradiction

theorem pending_is_short {c : Contract} {s t : Point} {rows : List (Action × Point)}
    (ok : replay c s rows = some t) (pending : ¬ Boundary t) :
    rows.length < remaining c s := by
  obtain ⟨⟨_, age⟩, le⟩ := replay_bound ok
  simp [Boundary] at pending
  have pos := active_positive t pending.1 pending.2
  have h := Nat.mul_le_mul_right c.window pos
  rw [Nat.one_mul] at h
  unfold remaining at *
  omega

/-- The final receiver needs the last acknowledgement for the same ticket
and sender. The obligation remains nonterminal at this cut. -/
theorem handoff_witness {c : Contract} {s t : Point} {rows : List (Action × Point)}
    {r : Nat} (start : s.receiver = none) (ok : replay c s rows = some t)
    (given : t.receiver = some r) :
    r ≠ c.owner ∧ isTerminal t.visit = false ∧
    ∃ earlier, rows = earlier ++ [(.handoff c.ticket c.owner r true, t)] := by
  induction rows generalizing s with
  | nil =>
    simp only [replay] at ok
    split at ok
    · cases ok
      simp [start] at given
    · contradiction
  | cons row rows ih =>
    obtain ⟨a,u⟩ := row
    simp only [replay] at ok
    split at ok
    · rename_i allowed
      by_cases owned : u.receiver = none
      · obtain ⟨other, live, prev, shape⟩ := ih owned ok
        exact ⟨other, live, (a,u) :: prev, by simp [shape]⟩
      · have noMore : rows = [] := by
          cases rows with
          | nil => rfl
          | cons x rest =>
            obtain ⟨b,v⟩ := x
            simp only [replay] at ok
            split at ok
            · rename_i next
              exact (owned next.2.2.2.1).elim
            · contradiction
        subst rows
        simp only [replay, ite_eq_left allowed.2.1, Option.some.injEq] at ok
        subst u
        obtain ⟨_, _, live, _, step⟩ := allowed
        cases a <;> simp_all
        rename_i ticket sender recipient ack
        obtain ⟨rfl, rfl, other, rfl, rfl⟩ := step
        simp_all
    · contradiction

inductive Verdict where
  | invalid | pending | settled | cancelled | handedOff
  deriving DecidableEq, Repr

/-- Initial age and custody refer to a fresh service interval. A short open
prefix stays pending. No amount of local service confirms business delivery. -/
def check (c : Contract) (initial : Point) (rows : List (Action × Point)) : Verdict :=
  if initial.age ≠ 0 ∨ initial.receiver ≠ none then .invalid else
  match replay c initial rows with
  | none => .invalid
  | some last =>
    if last.receiver.isSome then .handedOff else
    match last.visit with
    | .settled => .settled
    | .cancelled => .cancelled
    | _ => .pending

end RuleEvolutionProgress
