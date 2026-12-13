import Std

namespace Stack

-- The final map exposes index + 1 for a live entry and zero when absent.
-- Cells below the previous offset need no visit. No uniqueness or ordering
-- requirement is imposed on the changed IDs.
variable {K : Type}

def bound (index : K → Nat) (floor : Nat) : List K → Nat
  | [] => floor
  | v :: vs => max (index v) (bound index floor vs)

theorem includes (index : K → Nat) (floor : Nat) (keys : List K) :
    floor ≤ bound index floor keys ∧ ∀ k ∈ keys, index k ≤ bound index floor keys := by
  induction keys with
  | nil => simp [bound]
  | cons a rest ih =>
    rw [bound]
    refine ⟨Nat.le_trans ih.1 (Nat.le_max_right _ _), ?_⟩
    intro k hk
    rcases List.mem_cons.mp hk with rfl | h
    · exact Nat.le_max_left _ _
    · exact Nat.le_trans (ih.2 k h) (Nat.le_max_right _ _)

theorem least (index : K → Nat) (floor limit : Nat) (keys : List K)
    (lo : floor ≤ limit) (hi : ∀ k ∈ keys, index k ≤ limit) :
    bound index floor keys ≤ limit := by
  induction keys with
  | nil => exact lo
  | cons a rest ih =>
    rw [bound]
    exact Nat.max_le.mpr ⟨hi a (by simp), ih (fun k h => hi k (by simp [h]))⟩

-- full enumerates live entries. For removed results the final index is zero.
-- A newly large index can only belong to an ID in the output batch.
theorem finish (index : K → Nat) (floor : Nat) (full outputs : List K)
    (absent : ∀ k, k ∉ full → index k = 0)
    (frame : ∀ k, k ∉ outputs → index k ≤ floor) :
    bound index floor full = bound index floor outputs := by
  have ha := includes index floor full
  have hb := includes index floor outputs
  apply Nat.le_antisymm
  · apply least _ _ _ _ hb.1
    intro k _
    by_cases h : k ∈ outputs
    · exact hb.2 k h
    · exact Nat.le_trans (frame k h) hb.1
  · apply least _ _ _ _ ha.1
    intro k _
    by_cases h : k ∈ full
    · exact ha.2 k h
    · simp [absent k h]

def visits : Nat → Nat
  | 0 => 0
  | n+1 => visits n + n + 1

theorem scan_cost (n : Nat) : 2 * visits n = n * (n+1) := by
  induction n with
  | zero => rfl
  | succ n ih =>
    rw [visits, Nat.add_mul  n 1 (n+1+1), Nat.mul_add n (n+1) 1]
    omega

#print axioms finish
#print axioms scan_cost
end Stack
