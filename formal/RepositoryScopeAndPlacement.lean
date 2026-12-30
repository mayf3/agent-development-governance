/-
Module 26: RepositoryScopeAndPlacement
A closed-world model of repository authority: charter, admission, transfer,
the legacy-debt ratchet and document placement. Parts C and D state the
layering and unfamiliar-team properties of the sibling boundary protocol so
that both protocols can be read against one model.

Core invariants (0 sorry, 0 custom axioms, Lean 4.19 pure core, no Mathlib):
  A. A legal admission step preserves the scope invariant.
  B. Every state reachable through legal steps satisfies the scope invariant.
  C. Without a charter amendment, all content stays inside the initial charter.
  D. A unit carrying an undeclared concern is rejected; amending first is the
     only legal way to admit it.
  E. A denylist gate is sound for a charter exactly when it covers the whole
     complement of the charter.
  F. Strictly stratified dependencies cannot form a cycle of any length.
  G. A kernel decision with a business special case is not invariant under
     business-vocabulary substitution; a pure kernel decision is.
  H. Placed root documents are entrypoints, and root documents whose names are
     all declared entrypoints are bounded by the declared list.
  I. Under the ratchet debt is a set that never gains a path: every reachable
     debt is inside the initial debt, and an undeclared path never becomes debt.

What the model does not cover: legacy debt inside the scope invariant, the
contents of a unit, the index and ignore rules of a documentation root, and
which responsibility a unit's owner names. The checker implements those; see
the protocol for the exact correspondence.
-/

namespace RepositoryScopeAndPlacement

/-! ### Part A: Charters and the scope invariant (A, B, C, D) -/

/-- A unit is a directory, package or top-level file. It carries the concerns it serves. -/
structure Unit (α : Type) where
  name : String
  concerns : List α
  deriving Repr

/-- A charter is the closed set of concerns a repository may serve. -/
abbrev Charter (α : Type) := α → Bool

/-- A unit is within a charter when every one of its concerns is declared. -/
def within (C : Charter α) (u : Unit α) : Bool :=
  u.concerns.all C

structure Repo (α : Type) where
  charter : Charter α
  units : List (Unit α)

/-- The scope invariant: every unit in the repository serves only declared concerns. -/
def Scoped (r : Repo α) : Prop :=
  ∀ u ∈ r.units, within r.charter u = true

/-- Admission: move or add a unit into the repository. -/
def admit (r : Repo α) (u : Unit α) : Repo α :=
  { r with units := u :: r.units }

/-- Removal: take a unit out of the repository. -/
def remove (r : Repo α) (u : Unit α) : Repo α :=
  { r with units := r.units.filter (fun x => x.name != u.name) }

/-- Amendment: extend the charter by one concern. Authorization is an authority question
    outside this model; the point is that it is the only transition that moves the boundary. -/
def amend (r : Repo α) (c : α) [DecidableEq α] : Repo α :=
  { r with charter := fun x => r.charter x || decide (x = c) }

inductive Step (α : Type) where
  | admit (u : Unit α)
  | remove (u : Unit α)
  | amend (c : α)
  deriving Repr

/-- A step is legal in a state when it needs no undeclared authority. -/
def legal [DecidableEq α] (r : Repo α) : Step α → Prop
  | .admit u => within r.charter u = true
  | .remove _ => True
  | .amend _ => True

def apply [DecidableEq α] (r : Repo α) : Step α → Repo α
  | .admit u => admit r u
  | .remove u => remove r u
  | .amend c => amend r c

/-- Every step is legal in the state it is taken from. -/
def LegalTrace [DecidableEq α] (r : Repo α) : List (Step α) → Prop
  | [] => True
  | s :: ss => legal r s ∧ LegalTrace (apply r s) ss

def run [DecidableEq α] (r : Repo α) : List (Step α) → Repo α
  | [] => r
  | s :: ss => run (apply r s) ss

/-- No step of the trace amends the charter. -/
def NoAmend (α : Type) : List (Step α) → Prop
  | [] => True
  | .admit _ :: ss => NoAmend α ss
  | .remove _ :: ss => NoAmend α ss
  | .amend _ :: _ => False

theorem within_mono {C D : Charter α} (h : ∀ x, C x = true → D x = true) (u : Unit α) :
    within C u = true → within D u = true := by
  simp only [within, List.all_eq_true]
  exact fun hw c hc => h c (hw c hc)

/-- **A.** Admission of a unit within the charter preserves the scope invariant. -/
theorem scoped_admit {r : Repo α} (h : Scoped r) (u : Unit α) (hu : within r.charter u = true) :
    Scoped (admit r u) := by
  intro x hx
  change x ∈ u :: r.units at hx
  rw [List.mem_cons] at hx
  cases hx with
  | inl e => exact e ▸ hu
  | inr m => exact h x m

/-- **A.** Removal preserves the scope invariant. -/
theorem scoped_remove {r : Repo α} (h : Scoped r) (u : Unit α) : Scoped (remove r u) := by
  intro x hx
  change x ∈ r.units.filter (fun y => y.name != u.name) at hx
  rw [List.mem_filter] at hx
  exact h x hx.1

/-- **A.** Extending the charter preserves the scope invariant: the old charter implies the new one. -/
theorem scoped_amend {r : Repo α} [DecidableEq α] (h : Scoped r) (c : α) : Scoped (amend r c) :=
  fun x hx => within_mono (C := r.charter) (D := (amend r c).charter)
    (fun y hy => by simp [amend, hy]) x (h x hx)

/-- **A.** Every legal step preserves the scope invariant. -/
theorem scoped_step {r : Repo α} [DecidableEq α] (h : Scoped r) (s : Step α) (hs : legal r s) :
    Scoped (apply r s) := by
  cases s with
  | admit u => exact scoped_admit h u hs
  | remove u => exact scoped_remove h u
  | amend c => exact scoped_amend h c

/-- **B.** Every state reachable from a scoped state through legal steps is scoped. -/
theorem scoped_run {r : Repo α} [DecidableEq α] (steps : List (Step α)) :
    Scoped r → LegalTrace r steps → Scoped (run r steps) := by
  induction steps generalizing r with
  | nil => intro h _; exact h
  | cons s ss ih =>
    intro h hl
    obtain ⟨hs, hrest⟩ := hl
    exact ih (r := apply r s) (scoped_step h s hs) hrest

/-- **C.** Without amendment the charter of the final state is the initial charter, pointwise. -/
theorem run_charter_eq [DecidableEq α] (r : Repo α) (steps : List (Step α)) :
    NoAmend α steps → ∀ x, (run r steps).charter x = r.charter x := by
  induction steps generalizing r with
  | nil => intro _ _; rfl
  | cons s ss ih =>
    intro hn x
    cases s with
    | admit u => rw [run, apply]; exact ih (admit r u) hn x
    | remove u => rw [run, apply]; exact ih (remove r u) hn x
    | amend c => exact absurd hn (by simp [NoAmend])

/-- **C.** Without amendment, every concern ever present is inside the initial charter. -/
theorem content_within_initial_charter [DecidableEq α] {r : Repo α} {steps : List (Step α)}
    (h : Scoped r) (hl : LegalTrace r steps) (hn : NoAmend α steps) :
    ∀ u ∈ (run r steps).units, ∀ c ∈ u.concerns, r.charter c = true := by
  have hs := scoped_run steps h hl
  have hc := run_charter_eq r steps hn
  intro u hu c hc'
  have hw := hs u hu
  simp only [within, List.all_eq_true] at hw
  rw [← hc c]
  exact hw c hc'

/-- **D.** A unit whose only concern is undeclared cannot be admitted. -/
theorem undeclared_unit_rejected {r : Repo α} {c : α} (hc : r.charter c = false) [DecidableEq α] :
    legal r (.admit ⟨"new", [c]⟩) ↔ False := by
  simp [legal, within, hc]

/-- **D.** Without amendment an undeclared concern never enters the repository at all. -/
theorem undeclared_never_admitted [DecidableEq α] {r : Repo α} {c : α} (hc : r.charter c = false)
    {steps : List (Step α)} (hs : Scoped r) (hl : LegalTrace r steps) (hn : NoAmend α steps) :
    ∀ u ∈ (run r steps).units, c ∉ u.concerns := by
  intro u hu hmem
  have h := content_within_initial_charter hs hl hn u hu c hmem
  rw [h] at hc
  exact Bool.noConfusion hc

/-- **D.** After amending the charter, the same unit is admissible: amendment is the gate. -/
theorem amend_then_admit [DecidableEq α] (r : Repo α) (c : α) :
    legal (apply r (.amend c)) (.admit ⟨"new", [c]⟩) ↔ True := by
  simp [apply, legal, within, amend]

/-! ### Part B: Why a denylist is not enough (E) -/

/-- A denylist gate passes a unit when none of its concerns is banned. -/
def passesDenylist (banned : α → Bool) (u : Unit α) : Bool :=
  u.concerns.all (fun c => !banned c)

/-- **E.** A denylist is sound for a charter exactly when it bans the whole complement of the
    charter. Anything short of enumerating the unknown leaves a gap. -/
theorem denylist_sound_iff_covers_complement (C banned : α → Bool) :
    (∀ u : Unit α, passesDenylist banned u = true → within C u = true)
      ↔ (∀ c, C c = false → banned c = true) := by
  constructor
  · intro h c hc
    cases hb : banned c with
    | false =>
      exfalso
      have hp : passesDenylist banned ⟨"x", [c]⟩ = true := by simp [passesDenylist, hb]
      have hw := h _ hp
      simp only [within, List.all_eq_true] at hw
      have := hw c (List.mem_singleton_self c)
      rw [this] at hc
      exact Bool.noConfusion hc
    | true => rfl
  · intro h u hu
    simp only [within, List.all_eq_true]
    intro c hc
    cases hC : C c with
    | true => rfl
    | false =>
      have hb : banned c = true := h c hC
      simp only [passesDenylist, List.all_eq_true] at hu
      have hv := hu c hc
      rw [hb] at hv
      exact Bool.noConfusion hv

/-- **E.** Concrete counterexample: an unenumerated concern passes the denylist while the
    charter rejects it. -/
theorem denylist_admits_unenumerated_concern (C banned : α → Bool) (c : α)
    (hC : C c = false) (hb : banned c = false) :
    passesDenylist banned ⟨"new", [c]⟩ = true ∧ within C ⟨"new", [c]⟩ = false := by
  simp [passesDenylist, within, hC, hb]

/-! ### Part C: Stratified dependencies (the boundary protocol's layering rule) -/

/-- A dependency is legal only from a higher layer to a strictly lower one. -/
def mayDepend (layer : σ → Nat) (i j : σ) : Prop := layer i > layer j

/-- **F.** Two repositories cannot depend on each other. -/
theorem no_two_cycle {layer : σ → Nat} {i j : σ} (h₁ : mayDepend layer i j) (h₂ : mayDepend layer j i) :
    False := Nat.lt_asymm h₁ h₂

/-- A dependency path starting at `i`. -/
def Path (layer : σ → Nat) : σ → List σ → Prop
  | _, [] => True
  | i, j :: js => mayDepend layer i j ∧ Path layer j js

/-- Along a legal path every layer is strictly below the starting layer. -/
theorem path_lowers {layer : σ → Nat} : ∀ (i : σ) (js : List σ), Path layer i js → ∀ j ∈ js, layer j < layer i := by
  intro i js
  induction js generalizing i with
  | nil => intro _ j hj; cases hj
  | cons k ks ih =>
    intro h j hj
    have hlt : layer k < layer i := h.1
    rw [List.mem_cons] at hj
    cases hj with
    | inl e => exact e ▸ hlt
    | inr m => exact Nat.lt_trans (ih (i := k) h.2 j m) hlt

/-- **F.** No dependency path of any length returns to its start. -/
theorem no_cycle {layer : σ → Nat} (i : σ) (js : List σ) (h : Path layer i (js ++ [i])) : False :=
  Nat.lt_irrefl (n := layer i)
    (path_lowers i _ h i (List.mem_append_right _ (List.mem_singleton_self i)))

/-! ### Part D: The unfamiliar-team substitution test (the boundary protocol's kernel rule) -/

/-- Deployment-facing inputs: business-independent core values and a business vocabulary. -/
structure Config (β : Type) where
  core : Nat
  nouns : List β
  deriving Repr

/-- A kernel decision with a special case for one business. -/
def decideSpecial [BEq β] (game : β) (cfg : Config β) : Nat :=
  if cfg.nouns.any (fun n => n == game) then 1 else cfg.core * 2

/-- A pure kernel decision: it reads only business-independent inputs. -/
def decidePure (cfg : Config β) : Nat := cfg.core * 2

/-- Replace every business noun by a stranger team's value. -/
def substitute (σ : β → β) (cfg : Config β) : Config β :=
  { cfg with nouns := cfg.nouns.map σ }

/-- **G.** A pure kernel decision is invariant under every business-vocabulary substitution. -/
theorem pure_invariant (σ : β → β) (cfg : Config β) :
    decidePure (substitute σ cfg) = decidePure cfg := rfl

/-- **G.** A kernel with a business special case is not invariant: one substitution changes the
    decision for the very deployment the special case was written for. -/
theorem special_not_invariant [DecidableEq β] (game other : β) (h : other ≠ game) :
    decideSpecial game (substitute (fun _ => other) ⟨3, [game]⟩)
      ≠ decideSpecial game ⟨3, [game]⟩ := by
  have h1 : ([other] : List β).any (fun n => n == game) = false := by
    rw [List.any_cons, List.any_nil, beq_false_of_ne h, Bool.or_false]
  have h2 : ([game] : List β).any (fun n => n == game) = true := by
    rw [List.any_cons, List.any_nil, beq_self_eq_true, Bool.true_or]
  simp [decideSpecial, substitute, h1, h2] <;> omega

/-! ### Part E: Document placement (H) -/

/-- Artifact kinds. Each has exactly one legal effect, hence exactly one home. -/
inductive DocKind where
  | authority | decision | change | guide | evidence | release | entrypoint
  deriving DecidableEq, Repr

/-- The one home of each kind. Only entrypoints live at the repository root. -/
def home : DocKind → String
  | .authority => "docs/specs"
  | .decision => "docs/decisions"
  | .change => "docs/changes"
  | .guide => "docs/guides"
  | .evidence => "docs/evidence"
  | .release => "docs/releases"
  | .entrypoint => "."

structure Doc where
  kind : DocKind
  parent : String
  name : String
  deriving Repr

/-- A document is placed when its parent directory is the home of its kind. -/
def Placed (d : Doc) : Prop := d.parent = home d.kind

/-- The root documents of a corpus. -/
def RootDocs (ds : List Doc) : List Doc := ds.filter (fun d => d.parent == ".")

/-- **H.** When every root document is placed, every root document is an entrypoint.
    The premise ranges over root documents only. -/
theorem root_docs_are_entrypoints {ds : List Doc} (h : ∀ d ∈ RootDocs ds, Placed d) :
    ∀ d ∈ RootDocs ds, d.kind = .entrypoint := by
  intro d hd
  have hp := h d hd
  simp only [RootDocs, List.mem_filter] at hd
  have hr : d.parent = "." := of_decide_eq_true hd.2
  cases d with
  | mk k p n =>
    cases k <;> simp_all [Placed, home]

/-- The declared names of root entrypoint files. -/
def entrypointNames : List String :=
  ["README.md", "LICENSE", "CONTRIBUTING.md", "AGENTS.md", "CHANGELOG.md", "VERSION",
   "SECURITY.md", "CODE_OF_CONDUCT.md"]

/-- A root document whose name is a declared entrypoint name. -/
def IsDeclaredEntrypoint (d : Doc) : Prop := d.name ∈ entrypointNames

/-- A list of distinct names all drawn from `m` is at most as long as `m`. -/
theorem nodup_mem_length_le : ∀ (l m : List String), l.Nodup → (∀ x ∈ l, x ∈ m) → l.length ≤ m.length := by
  intro l
  induction l with
  | nil => intro m _ _; exact Nat.zero_le _
  | cons a l ih =>
    intro m hnd hall
    rw [List.nodup_cons] at hnd
    obtain ⟨hnl, hd⟩ := hnd
    have hne : ∀ x ∈ l, x ≠ a := fun x hx hxa => hnl (hxa ▸ hx)
    have hsub : ∀ x ∈ l, x ∈ m.erase a := fun x hx => (List.mem_erase_of_ne (hne x hx)).2 (hall x (List.mem_cons_of_mem _ hx))
    have hlen := ih (m.erase a) hd hsub
    have hmem : a ∈ m := hall a List.mem_cons_self
    rw [List.length_erase_of_mem hmem] at hlen
    have hm : 0 < m.length := List.length_pos_of_mem hmem
    show l.length + 1 ≤ m.length
    omega

/-- **H.** Root documents with distinct declared entrypoint names are bounded by the declared list,
    however many documents the corpus holds. -/
theorem root_docs_bounded {ds : List Doc} (h : ∀ d ∈ RootDocs ds, IsDeclaredEntrypoint d)
    (hnd : ((RootDocs ds).map Doc.name).Nodup) :
    (RootDocs ds).length ≤ entrypointNames.length := by
  have := nodup_mem_length_le ((RootDocs ds).map Doc.name) entrypointNames hnd
    (fun n hn => by
      simp only [List.mem_map] at hn
      obtain ⟨d, hd, rfl⟩ := hn
      exact h d hd)
  rwa [List.length_map] at this

/-! ### Part F: The legacy-debt ratchet (I) -/

/-- A ratchet step: the new debt is a subset of the old debt. -/
def RatchetStep (before after : List String) : Prop := ∀ p ∈ after, p ∈ before

/-- The paths in `now` that are not in `before`: exactly what the checker reports as added debt. -/
def addedDebt (before : List String) : List String → List String
  | [] => []
  | p :: rest => if p ∈ before then addedDebt before rest else p :: addedDebt before rest

/-- A ratchet trace: every recorded debt is a subset of the previous one. -/
inductive DebtTrace : List String → List (List String) → Prop
  | nil (d : List String) : DebtTrace d []
  | step (d d' : List String) (ds : List (List String)) : RatchetStep d d' → DebtTrace d' ds → DebtTrace d (d' :: ds)

/-- **I.** Under the ratchet no reachable debt holds a path outside the initial debt. -/
theorem debt_never_grows : ∀ {d : List String} {ds : List (List String)}, DebtTrace d ds →
    ∀ d' ∈ ds, ∀ p ∈ d', p ∈ d := by
  intro d ds h
  induction h with
  | nil => intro d' hd'; cases hd'
  | step d d' ds hsub hrest ih =>
    intro d'' hd'' p hp
    rw [List.mem_cons] at hd''
    cases hd'' with
    | inl e => exact hsub p (e ▸ hp)
    | inr m => exact hsub p (ih d'' m p hp)

/-- **I.** A path that is not debt at the start never becomes debt. -/
theorem no_new_debt {d : List String} {ds : List (List String)} (h : DebtTrace d ds) (p : String) (hp : p ∉ d) :
    ∀ d' ∈ ds, p ∉ d' := by
  intro d' hd' hmem
  exact hp (debt_never_grows h d' hd' p hmem)

/-- **I.** A step passes the checker's added-debt test exactly when it adds nothing. -/
theorem ratchet_step_iff_no_added_debt (before after : List String) :
    addedDebt before after = [] ↔ RatchetStep before after := by
  induction after with
  | nil =>
    exact ⟨fun _ => fun q hq => absurd hq List.not_mem_nil, fun _ => rfl⟩
  | cons p rest ih =>
    show (if p ∈ before then addedDebt before rest else p :: addedDebt before rest) = [] ↔ _
    split
    · next hp =>
      rw [ih]
      constructor
      · intro h q hq
        rw [List.mem_cons] at hq
        cases hq with
        | inl e => exact e ▸ hp
        | inr m => exact h q m
      · intro h q hq
        exact h q (List.mem_cons_of_mem _ hq)
    · next hp =>
      constructor
      · intro h
        cases h
      · intro h
        exact absurd (h p List.mem_cons_self) hp

end RepositoryScopeAndPlacement
