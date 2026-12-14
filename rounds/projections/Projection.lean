/- The original program performs checked reads at the selected
   indices in source order. The target takes only the prefix covering
   the maximum index, unpacks and keeps the indicated fields. -/
namespace Projection
open Window Replay

def needed : List Nat → Nat
  | [] => 0
  | i::is => max (i+1) (needed is)

def gather {α : Type} (xs : List α) : List Nat → Option (List α)
  | [] => some []
  | i::is => do
    let x ← xs[i]?
    let tail ← gather xs is
    pure (x :: tail)

def read {α : Type} (xs : List α) (fields : List Nat) : Option (List α) :=
  (Window.target xs (needed fields)).bind fun frame => gather frame fields

theorem covers (fields : List Nat) (count : Nat) :
    needed fields ≤ count ↔ ∀ i ∈ fields, i < count := by
  induction fields with
  | nil => simp [needed]
  | cons i rest ih => simp [needed, Nat.max_le, ih,Nat.succ_le_iff]

theorem succeeds {α : Type} (xs : List α) (fields : List Nat) :
    (gather xs fields).isSome ↔ needed fields ≤ xs.length := by
  induction fields with
  | nil => simp [gather, needed]
  | cons i rest ih =>
    rw [gather,needed]
    by_cases h : i < xs.length
    · simp [Nat.max_le,h]
      cases e : gather xs rest <;> simp [e] at ih ⊢
      all_goals omega
    · simp [Nat.max_le,h,Nat.succ_le_iff]

theorem takeGather {α : Type} (xs : List α) (fields : List Nat) (n : Nat)
    (bound : needed fields ≤ n) :
    gather (xs.take n) fields = gather xs fields := by
  induction fields with
  | nil => rfl
  | cons i rest ih =>
    rw [needed,Nat.max_le] at bound
    have h : i < n := bound.left
    rw [gather,gather,ih bound.right,List.getElem?_take]
    simp [h]

theorem same {α : Type} (xs : List α) (fields : List Nat) :
    read xs fields = gather xs fields := by
  unfold read Window.target
  split
  · exact takeGather xs fields _ (by omega)
  · have h := succeeds xs fields
    cases e : gather xs fields <;> simp [e] at h ⊢
    omega

theorem continuation {α β : Type} (xs : List α) (fields : List Nat) (start : Nat)
    (next : Option (List α) → β) :
    next (read (xs.drop start) fields) = next (gather (xs.drop start) fields) := by
  rw [same]

theorem wrongOrder :
    read [1, 2, 3, 4] [3,0,2] ≠ read [1, 2, 3, 4] [0,2,3] := by decide

theorem wrongCount : read [1, 2, 3] [0,1,3] = none := by decide

theorem validCell (fields : List Nat) (i offset size : Nat)
    (seen : i ∈ fields) (inside : offset < size) :
    size*i+offset < size*needed fields := by
  have bound := (covers fields (needed fields)).mp (by omega) i seen
  exact inFrame _ _ _ _ bound inside

#print axioms covers
#print axioms succeeds
#print axioms takeGather
#print axioms same
#print axioms continuation
#print axioms wrongOrder
#print axioms wrongCount
#print axioms validCell
end Projection
