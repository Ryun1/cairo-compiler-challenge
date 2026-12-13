-- Load after Region.lean and wide/Wide.lean.
namespace Difference
open Region Wide

def field (a : Nat) (xs : List Nat) :=
  xs.foldl (fun x y => (x + P - y) % P) a

theorem collapse (a : Nat) (xs : List Nat) (ha : a < P) (bound : xs.sum < P) :
    field a xs = (a + P - xs.sum) % P := by
  induction xs generalizing a with
  | nil =>
    simp [field, Nat.mod_eq_of_lt ha]
  | cons x xs ih =>
    rw [List.sum_cons] at bound ⊢
    change field ((a + P - x) % P) xs = _
    rw [ih _ (Nat.mod_lt _ (by decide)) (by omega)]
    rw [Nat.add_sub_assoc (by omega : xs.sum ≤ P),
        Nat.mod_add_mod, show a + P - x + (P - xs.sum) =
          a + P - (x + xs.sum) + P by omega, Nat.add_mod_right]

theorem bounded (xs : List Nat) (ht : ∀ x ∈ xs, x < R) :
    xs.sum ≤ xs.length * (R - 1) := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have hx := ht x (by simp)
    have rest := ih (fun y hy => ht y (List.mem_cons_of_mem _ hy))
    rw [List.sum_cons, List.length_cons, Nat.add_mul, Nat.one_mul]
    omega

-- All witnesses allowed by the existing splitter, including the exceptional
-- high-limb branch. Equivalence includes completeness of the chosen branch.
theorem exact (a : Nat) (xs : List Nat) (ha : a < R) (ht : ∀ x ∈ xs, x < R)
    (cap : xs.length ≤ 256) (out : Option Nat) :
    Split (field a xs) out ↔ out = Subtotal.sequential a xs := by
  have hx := bounded xs ht
  have upper := Nat.mul_le_mul_right (R-1) cap
  have hP : 256 * (R-1) + R < P := by decide
  rw [collapse a xs (by omega) (by omega), split_spec _ (Nat.mod_lt _ (by decide)),
      Subtotal.checked_sub]
  by_cases h : xs.sum ≤ a
  · rw [ite_eq_left h, Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega),
        ite_eq_left (by omega), show a+P-xs.sum-P = a-xs.sum by omega]
  · rw [ite_eq_right h, Nat.mod_eq_of_lt (by omega), ite_eq_right (by omega)]

#print axioms Difference.exact
end Difference
