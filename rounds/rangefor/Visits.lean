namespace RangeFor
open Signed Charges
abbrev R : Int := 2^128

-- The CASM constructor accepts just one of these two range-check
-- constraints. Model arbitrary hints, including negative signed endpoints.
theorem constructor (d : Int) (lo : -R < d) (hi : d < R) :
    (d % P < R ↔ 0 ≤ d) ∧ ((d+R)%P < R ↔ d < 0) := by
  have hp : 2*R < P := by decide
  have h := Int.emod_eq_of_lt (a := d+R) (b := P) (by omega) (by omega)
  by_cases pos : 0 ≤ d
  · rw [h,Int.emod_eq_of_lt pos (by omega)]; omega
  · have w : d % P = (d+P)%P := by simp
    rw [h,w,Int.emod_eq_of_lt (by omega) (by omega)]
    omega

-- A pop cannot jump on an empty range. Its nonempty branch increments
-- the field encoding of the cursor while returning the old value.
theorem pop (a b : Int) (ok : a ≤ b) (width : b-a < R) :
    (((b%P-a%P)%P ≠ 0) ↔ a < b) ∧
    (a%P+1)%P = (a+1)%P := by
  have hp : R < P := by decide
  have wf : 0 ≤ b-a := by omega
  have h := representation .sub b a
  simp only [run] at h
  rw [h,Int.emod_eq_of_lt wf (by omega)]
  exact ⟨by omega, by simp [Int.emod_add_emod]⟩

-- Permit arbitrary partial visits on exit, even at exhaustion.
inductive Trace (b : Int) : Int → Nat → Prop
  | halt {a} : Trace b a 0
  | last {a} : Trace b a 1
  | recur {a n} : a < b → Trace b (a+1) n → Trace b a (n+1)

theorem visits {a b : Int} {n : Nat} (t : Trace b a n) (h : a ≤ b) :
    (n : Int) ≤ b-a+1 := by
  induction t with
  | halt | last => omega
  | recur lt _ ih =>
    have := ih (by omega)
    omega

theorem loop (r domain : Range) (ls : List Limit) (rows : List (List Edit))
    (a b : Int) (ha : inside domain a) (hb : inside domain b)
    (t : Trace b (min a b) rows.length)
    (width : r.hi-r.lo < P)
    (ok : accept (domain.hi-domain.lo+1).toNat ls (-r.lo) r.hi)
    (localProof : ∀ row ∈ rows, Visit ls row) :
    original r 0 rows.flatten = some (promoted r 0 rows.flatten) := by
  have count := visits t (by omega)
  unfold inside at ha hb
  exact bounded r ls rows _ width ok (by omega) localProof

#print axioms constructor
#print axioms pop
#print axioms visits
#print axioms loop
end RangeFor
