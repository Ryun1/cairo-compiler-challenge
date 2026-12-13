-- Load after Region.lean and wide/Wide.lean.
namespace Borrow
open Region Wide

-- One range-checked scalar subtraction on a proven subtotal.
theorem fused (a : Nat) (xs : List Nat) (ha : a < R) (bound : xs.sum < R)
    (out : Option Nat) :
    Subtotal.CheckedSub a (xs.foldl (fun x y => (x+y)%P) 0) out ↔
      out = Subtotal.sequential a xs := by
  rw [Subtotal.sub_no_wrap _ bound, Subtotal.sub_branch _ _ ha bound, Subtotal.checked_sub]

-- Each step of the prefix plan may use any admissible hint. It stops
-- at the first failed borrow and does not evaluate later subtractions.
def run : Nat → List Nat → Option Nat → Prop
  | a, [], out => out = some a
  | a, x::xs, out => ∃ mid, Subtotal.CheckedSub a x mid ∧
      match mid with
      | none => out = none
      | some b => run b xs out

theorem prefix_plan (a : Nat) (xs : List Nat) (ha : a < R)
    (ht : ∀ x ∈ xs, x < R) (out : Option Nat) :
    run a xs out ↔ out = Subtotal.sequential a xs := by
  induction xs generalizing a with
  | nil => simp [run, Subtotal.sequential]
  | cons x xs ih =>
    have hx := ht x (by simp)
    have rest := fun y hy => ht y (List.mem_cons_of_mem x hy)
    rw [run, Subtotal.sequential]
    simp only [Subtotal.sub_branch a x ha hx, exists_eq_left]
    by_cases h : x ≤ a
    · rw [ite_eq_left h, ite_eq_left h]
      exact ih (a-x) (by omega) rest
    · rw [ite_eq_right h, ite_eq_right h]

#print axioms Borrow.fused
#print axioms Borrow.prefix_plan
end Borrow
