/-
Module 27: ScopeRootRetirement
The census of direct children under a list of scope roots, and the one
property the checker needs when a root is retired: a root whose directory has
no children contributes nothing, so removing it from the charter leaves every
censused child where it was, while a root that still has a child cannot be
dropped without losing that child from the census.

Core invariants (0 sorry, 0 custom axioms, Lean 4.19 pure core, no Mathlib):
  J. Retiring a root without children leaves the census unchanged.
  K. A root with a child cannot be retired without losing that child.

What the model does not cover: whether a directory exists on disk, ignore
rules, or which entries are units. The checker reads the candidate tree; see
AGENT_REPOSITORY_SCOPE_V2 for the contract.
-/

namespace ScopeRootRetirement

/-- The children censused under each scope root in `roots`, as (root, child) pairs. -/
def census (children : String → List String) : List String → List (String × String)
  | [] => []
  | r :: rs => (children r).map (fun c => (r, c)) ++ census children rs

/-- Membership in the census of a cons list: the head's own children or the tail's census. -/
theorem mem_census_cons (children : String → List String) (r' : String) (rs : List String)
    (r c : String) :
    (r, c) ∈ census children (r' :: rs) ↔ (r' = r ∧ c ∈ children r') ∨ (r, c) ∈ census children rs := by
  show (r, c) ∈ (children r').map (fun c => (r', c)) ++ census children rs ↔ _
  rw [List.mem_append, List.mem_map]
  constructor
  · rintro (⟨a, ha, heq⟩ | h)
    · injection heq with h1 h2; subst h2; exact Or.inl ⟨h1, ha⟩
    · exact Or.inr h
  · rintro (⟨h1, ha⟩ | h)
    · exact Or.inl ⟨c, ha, by rw [h1]⟩
    · exact Or.inr h

/-- **J.** Retiring a root that has no children leaves the census unchanged. -/
theorem census_retire_empty (children : String → List String) (r : String) (rs : List String)
    (h : children r = []) : census children rs = census children (r :: rs) := by
  simp [census, h]

/-- **K.** A root that still has a child cannot be retired without losing that
child from the census: the pair is present before and absent after. -/
theorem census_retire_loses_child (children : String → List String) (r : String) (rs : List String)
    (hr : r ∉ rs) (c : String) (hc : c ∈ children r) :
    (r, c) ∉ census children rs ∧ (r, c) ∈ census children (r :: rs) := by
  have absent : (r, c) ∉ census children rs := by
    induction rs with
    | nil => simp [census]
    | cons r' rest ih =>
      rw [mem_census_cons]
      have hrest : r ∉ rest := fun hm => hr (List.mem_cons_of_mem _ hm)
      rintro (⟨hrr', _⟩ | h)
      · subst hrr'; exact hr List.mem_cons_self
      · exact ih hrest h
  exact ⟨absent, (mem_census_cons children r rs r c).2 (Or.inl ⟨rfl, hc⟩)⟩

end ScopeRootRetirement
