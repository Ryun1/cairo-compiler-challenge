-- The compiler checks the maximum number of visits, which may be strictly
-- larger than the number executed on any particular path.
namespace Charges
open Signed

theorem shrink {m n : Nat} (le : m ≤ n) (ls : List Limit)
    {a b a' b' : Int} (ha : a ≤ a') (hb : b ≤ b') (ok : accept n ls a b) :
    accept m ls a' b' := by
  induction ls generalizing a b a' b' with
  | nil => simp only [accept] at *; omega
  | cons l ls ih =>
    have hn : (m : Int) ≤ n := by omega
    have sign : (need l).lo ≤ 0 ∧ 0 ≤ (need l).hi := by
      cases l with
      | mk op t => cases op <;> simp only [need] <;> omega
    have lo := Int.mul_le_mul_of_nonpos_right hn sign.1
    have hi := Int.mul_le_mul_of_nonneg_right hn sign.2
    simp only [accept,times] at ok ⊢
    exact ⟨by omega, by omega, ih (by omega) (by omega) ok.2.2⟩

theorem bounded (r : Range) (ls : List Limit) (rows : List (List Edit)) (limit : Nat)
    (width : r.hi-r.lo < P) (ok : accept limit ls (-r.lo) r.hi)
    (count : rows.length ≤ limit) (visits : ∀ row ∈ rows, Visit ls row) :
    original r 0 rows.flatten = some (promoted r 0 rows.flatten) :=
  fusion r ls rows width (shrink count ls (Int.le_refl _) (Int.le_refl _) ok) visits

#print axioms shrink
#print axioms bounded
end Charges
