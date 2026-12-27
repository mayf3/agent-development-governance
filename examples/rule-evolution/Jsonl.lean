import PrimitiveCore.RuleEvolution

/-!
A decision projection of check_jsonl_no_banner_corruption on a stable,
readable, finite file. Each LF-delimited row is exactly "{}" (true) or "!"
(false). The empty list denotes zero bytes. Only ok=true admits the file.
The new check returns UNKNOWN on empty input, so this maps to false without
claiming malformed bytes. Parsing, concurrent writers, arbitrary input and
the runtime's correspondence to this projection require separate evidence.

Use Lean 4.19.0 and PrimitiveCore from primitives commit
a4aaf7d5c24ba922e2d2a54d77c14f620111ba50. With the compiled dependency
on LEAN_PATH, lean --run Jsonl.lean emits the finite differential vectors.
-/
namespace Jsonl
open PrimitiveCore.RuleEvolution

def oldRule (rows : List Bool) : Bool :=
  rows.head?.getD true && rows.getLast?.getD true

def step (valid row : Bool) : Bool := valid && row

def newRule (rows : List Bool) : Bool :=
  !rows.isEmpty && rows.foldl step true

def Required (rows : List Bool) : Prop :=
  rows ≠ [] ∧ ∀ b ∈ rows, b = true

def scope : Scope (List Bool) :=
  ⟨fun _ => True, Required, fun rows => ¬ Required rows⟩

theorem fold_iff (rows : List Bool) (initial : Bool) :
    rows.foldl step initial = true ↔ initial = true ∧ ∀ b ∈ rows, b = true := by
  induction rows generalizing initial with
  | nil => simp
  | cons b rest ih =>
    rw [List.foldl_cons, ih]
    simp [step, and_assoc]

theorem new_iff (rows : List Bool) : newRule rows = true ↔ Required rows := by
  simp [newRule, Required, fold_iff]

/-- Arbitrary unseen interior rows may surround the rejected record. -/
theorem interior_rejected (left right : List Bool) :
    let rows := [true] ++ left ++ [false] ++ right ++ [true]
    oldRule rows = true ∧ newRule rows = false := by
  intro rows
  constructor
  · unfold oldRule rows
    rw [List.getLast?_append]
    simp
  · apply Bool.eq_false_iff.mpr
    intro ok
    exact Bool.false_ne_true (((new_iff rows).mp ok).2 false (by simp [rows]))

theorem complete : Complete scope oldRule newRule := by
  have allGood : ∀ rows, scope.inside rows → scope.mustPass rows → newRule rows = true :=
    fun rows _ h => (new_iff rows).mpr h
  refine ⟨⟨fun _ _ yes no => no yes, ⟨[], trivial, by simp [scope, Required]⟩,
    ⟨[true], trivial, by simp [scope, Required], rfl⟩, ?_,
    fun rows i yes _ => allGood rows i yes, ?_⟩, allGood⟩
  · intro rows _ bad
    exact Bool.eq_false_iff.mpr fun ok => bad ((new_iff rows).mp ok)
  · intro rows _ np nn
    exact False.elim (nn np)

/-- The strict witness is nonempty, independent of the changed empty-file policy. -/
theorem strict : Strict scope oldRule newRule := by
  have h := interior_rejected [] []
  exact ⟨complete.1, [true, false, true], trivial,
    .inr ⟨by simp [scope, Required], h.1, h.2⟩⟩

theorem empty_not_admitted : oldRule [] = true ∧ newRule [] = false := by decide

def vectors : Nat → List (List Bool)
  | 0 => [[]]
  | n+1 =>
    let shorter := vectors n
    shorter.map (false :: ·) ++ shorter.map (true :: ·)

def bit (b : Bool) : Char := if b then '1' else '0'

end Jsonl

def main : IO Unit := do
  for n in [:9] do
    for rows in Jsonl.vectors n do
      let key := if rows.isEmpty then "-" else String.mk (rows.map Jsonl.bit)
      IO.println s!"{key}\t{Jsonl.bit (Jsonl.oldRule rows)}\t{Jsonl.bit (Jsonl.newRule rows)}"
