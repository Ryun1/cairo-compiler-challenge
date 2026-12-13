-- Load after ../signed/Signed.lean.
namespace Signed

theorem strip (a b : Int) (r o : Range)
    (hb : inside r b) (lo : inside o (a*r.lo)) (hi : inside o (a*r.hi)) :
    inside o (a*b) := by
  by_cases h : 0 ≤ a
  · exact ⟨Int.le_trans lo.1 (Int.mul_le_mul_of_nonneg_left hb.1 h),
           Int.le_trans (Int.mul_le_mul_of_nonneg_left hb.2 h) hi.2⟩
  · have neg : a ≤ 0 := by omega
    exact ⟨Int.le_trans hi.1 (Int.mul_le_mul_of_nonpos_left neg hb.2),
           Int.le_trans (Int.mul_le_mul_of_nonpos_left neg hb.1) lo.2⟩

def rectangle (l r o : Range) :=
  inside o (l.lo*r.lo) ∧ inside o (l.lo*r.hi) ∧
  inside o (l.hi*r.lo) ∧ inside o (l.hi*r.hi)

theorem corners (a b : Int) (l r o : Range) (ha : inside l a) (hb : inside r b)
    (cert : rectangle l r o) : inside o (a*b) := by
  obtain ⟨ll,lh,hl,hh⟩ := cert
  rw [Int.mul_comm]
  apply strip b a l o ha
  · rw [Int.mul_comm]; exact strip _ _ _ _ hb ll lh
  · rw [Int.mul_comm]; exact strip _ _ _ _ hb hl hh

-- Existing Sierra bounded_int_mul computes the four corner extrema.
-- Coverage and both attained endpoints imply minimality.
theorem least (l r o t : Range) (hl : l.lo ≤ l.hi) (hr : r.lo ≤ r.hi)
    (exactLo : ∃ a b, inside l a ∧ inside r b ∧ a*b = o.lo)
    (exactHi : ∃ a b, inside l a ∧ inside r b ∧ a*b = o.hi)
    (cert : rectangle l r o) (other : rectangle l r t) : subset o t := by
  obtain ⟨a,b,ha,hb,ea⟩ := exactLo
  obtain ⟨c,d,hc,hd,ec⟩ := exactHi
  have h := corners a b l r t ha hb other
  have k := corners c d l r t hc hd other
  have m := corners l.lo r.lo l r o ⟨Int.le_refl _,hl⟩ ⟨Int.le_refl _,hr⟩ cert
  simp only [subset,inside] at *
  omega

theorem multiply (a b : Int) (l r o t wide : Range)
    (ha : inside l a) (hb : inside r b) (cert : rectangle l r o)
    (fits : subset o t) (hw : subset t wide) :
    inside o (a*b) ∧ inside wide (a*b) ∧ checked t (a*b) = .value (a*b) ∧
    (a%P)*(b%P)%P = a*b%P := by
  have hc := corners a b l r o ha hb cert
  refine ⟨hc, ?_, ?_, (Int.mul_emod a b P).symm⟩
  · simp only [inside,subset] at *
    omega
  · simp only [checked,inside,subset] at *
    split <;> first | omega | (split <;> first | omega | rfl)

#print axioms Signed.least
#print axioms Signed.multiply
end Signed
