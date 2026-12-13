-- Load after Signed.lean and Product.lean.
namespace Signed

abbrev full : Range := ⟨-(2^127),2^127-1⟩

-- Model the standard implementation: absolute values, xor of signs,
-- two u128 limbs, a nonzero high-limb exit, then a sign-specific bound.
def signedMagnitude (x y : Int) : Option Int :=
  let neg := decide (x < 0) != decide (y < 0)
  let prod := x.natAbs * y.natAbs
  let high := prod / 2^128
  let low : Nat := prod % 2^128
  if high != 0 then none else
  if neg then
    if low ≤ 2^127 then some (-(low : Int)) else none
  else
    if low < 2^127 then some (low : Int) else none

theorem fitsMagnitude (x y : Int) (fits : inside full (x*y)) :
    signedMagnitude x y = some (x*y) := by
  simp only [inside] at fits
  have bound : (x*y).natAbs < 2^128 := by omega
  simp only [signedMagnitude, ← Int.natAbs_mul, Nat.div_eq_of_lt bound,
    Nat.mod_eq_of_lt bound, bne_self_eq_false, Bool.false_eq_true, ite_false]
  have neg (h : x*y ≤ 0) :
      (if (x*y).natAbs ≤ 2^127 then some (-((x*y).natAbs : Int)) else none) =
        some (x*y) := by
    rw [ite_eq_left (by omega), Int.ofNat_natAbs_of_nonpos h, Int.neg_neg]
  have pos (h : 0 ≤ x*y) :
      (if (x*y).natAbs < 2^127 then some ((x*y).natAbs : Int) else none) =
        some (x*y) := by
    rw [ite_eq_left (by omega), Int.natAbs_of_nonneg h]
  by_cases hx : x < 0 <;> by_cases hy : y < 0 <;>
      simp only [hx,hy,decide_true,decide_false,bne_self_eq_false,Bool.false_eq_true,
                 Bool.true_bne,Bool.false_bne,Bool.not_false,ite_true,ite_false]
  · exact pos (Int.mul_nonneg_of_nonpos_of_nonpos (by omega) (by omega))
  · exact neg (Int.mul_nonpos_of_nonpos_of_nonneg (by omega) (by omega))
  · exact neg (Int.mul_nonpos_of_nonneg_of_nonpos (by omega) (by omega))
  · exact pos (Int.mul_nonneg (by omega) (by omega))

theorem eliminate (x y : Int) (l r out : Range) (hx : inside l x) (hy : inside r y)
    (rect : rectangle l r out) (safe : subset out full) :
    signedMagnitude x y = some (x*y) ∧ inside out (x*y) ∧
    ∀ candidate : Int, inside full candidate → candidate % P = x%P*(y%P)%P → candidate = x*y := by
  have ho := corners x y l r out hx hy rect
  have fits : inside full (x*y) := by
    simp only [inside,subset] at *
    omega
  refine ⟨fitsMagnitude x y fits,ho,?_⟩
  intro value hv eq
  simp only [inside,full] at *
  apply unique _ _ (by omega) (by omega)
  exact eq.trans (Int.mul_emod _ _ _).symm

#print axioms Signed.eliminate
end Signed
