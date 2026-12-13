import Std

namespace Refine

def cast (limit value : Nat) : Option Nat :=
  if value < limit then some value else none

-- The first cast produces a real typed witness on its successful arm.
theorem success (x lo hi r : Nat) (smaller : lo < hi)
    (h : cast lo x = some r) : cast hi x = some r := by
  unfold cast at *
  split at h
  · rw [ite_eq_left (by omega)]
    exact h
  · contradiction

theorem failure (x lo hi : Nat) (smaller : lo ≤ hi)
    (h : cast hi x = none) : cast lo x = none := by
  unfold cast at *
  split at h
  · contradiction
  · rw [ite_eq_right (by omega)]

def emitted (a b x : Nat) : Option Nat × Option Nat :=
  match cast a x with
  | some r => (some r, if a < b then some r else cast b x)
  | none => (none, if b ≤ a then none else cast b x)

theorem both_paths (a b x : Nat) : emitted a b x = (cast a x, cast b x) := by
  unfold emitted
  cases h : cast a x with
  | none =>
    by_cases p : b ≤ a
    · simp [p, failure x b a p h]
    · simp [p]
  | some r =>
    by_cases p : a < b
    · simp [p, success x a b r p h]
    · simp [p]

example : cast 256 256 = none ∧ cast 65536 256 = some 256 := by decide
#print axioms both_paths
end Refine
