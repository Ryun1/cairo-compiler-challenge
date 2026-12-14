namespace Arithmetic

inductive Value where
  | pair (x y : Int)
  | panic (message : String)
  deriving DecidableEq
-- Across one exact addition or subtraction, the unbounded result is
-- never further than one width outside the signed/unsigned domain.
theorem near (lo hi x y : Int)
    (limits : lo ≤ 0 ∧ 0 ≤ hi)
    (a : lo ≤ x ∧ x ≤ hi) (b : lo ≤ y ∧ y ≤ hi) :
    let n := hi-lo+1
    (lo-n ≤ x+y ∧ x+y ≤ hi+n) ∧ (lo-n ≤ x-y ∧ x-y ≤ hi+n) := by
  dsimp
  omega

def adjust (lo hi z : Int) :=
  let n := hi-lo+1
  if z < lo then z+n else if z > hi then z-n else z

theorem modulo (lo hi z : Int)
    (nearby : lo-(hi-lo+1) ≤ z ∧ z ≤ hi+(hi-lo+1)) :
    lo ≤ adjust lo hi z ∧ adjust lo hi z ≤ hi ∧
    adjust lo hi z = lo + (z-lo) % (hi-lo+1) := by
  unfold adjust
  dsimp
  split
  · rw [← Int.add_mul_emod_self_right (z-lo) 1 (hi-lo+1), Int.one_mul, Int.emod_eq_of_lt (by omega) (by omega)]
    omega
  · split
    · rw [← Int.add_mul_emod_self_right (z-lo) (-1) (hi-lo+1), Int.neg_one_mul, Int.emod_eq_of_lt (by omega) (by omega)]
      omega
    · rw [Int.emod_eq_of_lt (by omega) (by omega)]
      omega

#print axioms near
#print axioms modulo
end Arithmetic
