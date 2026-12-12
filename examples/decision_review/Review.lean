import Std

/-! Standalone examples of three decision models. Each is intentionally
    specialized to one question. Git reads and user outcomes need other tests. -/
set_option autoImplicit false
namespace DecisionReview

/- T1. Fix one regular script present on both sides and a shared listed-byte
   manifest digest. The Git executable bits can differ independently. -/
structure Snapshot where
  digest : Nat
  candidateExec : Bool
  integrationExec : Bool

def correct (s : Snapshot) (same : Bool) : Prop :=
  same = (s.candidateExec == s.integrationExec)

theorem digest_insufficient (d : Nat) (policy : Nat → Bool) :
    ¬ ∀ s : Snapshot, s.digest = d → correct s (policy s.digest) := by
  let kept : Snapshot := ⟨d, true, true⟩
  let lost : Snapshot := ⟨d, true, false⟩
  have incompatible : ∀ b, correct kept b → ¬ correct lost b := by
    intro b
    cases b <;> simp [correct, kept, lost]
  intro all
  exact incompatible (policy d) (all kept rfl) (all lost rfl)

/-- With accurate bits for this exact path and these two trees we can decide
    equality. Both bits could be false. Launchability is outside the model. -/
theorem observed_modes (s : Snapshot) :
    correct s true ↔ s.candidateExec = s.integrationExec := by
  cases s with
  | mk _ a b => cases a <;> cases b <;> simp [correct]

/- H3. Two permitted report layouts, short and detailed. A matching layout
   yields six synthetic utility units. Both preferences have equal weight.
   One optional question reveals the preference perfectly. -/
def utility (pref layout : Bool) : Nat := if pref == layout then 6 else 0

def fixed (layout : Bool) : Nat := utility true layout + utility false layout

def worthAsking (cost : Nat) : Prop :=
  max (fixed true) (fixed false) + 2 * cost < utility true true + utility false false

theorem optional_threshold (cost : Nat) :
    worthAsking cost ↔ cost < 3 := by
  change 6 + 2 * cost < 12 ↔ cost < 3
  omega

theorem optional_cases :
    worthAsking 2 ∧ ¬ worthAsking 3 ∧ ¬ worthAsking 4 := by
  simp only [optional_threshold]
  decide

/- J6. An outstanding owner decision with no prior reply. A predicted answer
   leaves the reservation intact. Asking confers no approval or merge power. -/
structure Stage where
  ownerTurn : Bool
  prepared : Bool
  current : Bool

inductive Action where
  | ask
  | hold
  deriving DecidableEq

def ready (s : Stage) := s.ownerTurn && s.prepared && s.current

def route (s : Stage) : Action :=
  if s.ownerTurn then
    if s.prepared && s.current then .ask else .hold
  else .hold

theorem prompt_iff (s : Stage) :
    route s = .ask ↔ s.ownerTurn = true ∧ s.prepared = true ∧ s.current = true := by
  cases s with
  | mk t p c => cases t <;> cases p <;> cases c <;> decide

theorem rework :
    [⟨true, true, true⟩, ⟨false, false, true⟩, ⟨true, true, false⟩, ⟨true, true, true⟩].map
      route = [.ask, .hold, .hold, .ask] := by
  decide

/-- A project can impose an additional interruption rule. In that case
    readiness alone need not be sufficient for sending a notification. -/
def mayNotify (s : Stage) (quiet : Bool) : Prop :=
  route s = .ask ∧ quiet = false

theorem quiet_period (s : Stage) (ok : ready s = true) :
    ¬ mayNotify s true ∧ mayNotify s false := by
  have ask := (prompt_iff s).mpr (by simpa [ready, and_assoc] using ok)
  simp [mayNotify, ask]

end DecisionReview
