-- Use the arithmetic certificate, including multiplication, branches,
-- and the partial upper check from the monotone fusion experiment.
namespace Checked.Region

theorem total_cast {e : Expr} {out : Bounds} (h : Certificate e out)
    (m : Nat) (fits : out.hi ≤ m) : narrow m (field e) = eval e := by
  obtain ⟨he, hx, _⟩ := certified h
  simp only [narrow,ite_eq_left (Nat.le_trans hx.2 fits),he]

-- A conversion with a remaining failure arm uses a one-sided range check.
-- Both directions quantify over the actual accepted witness, independent
-- of the hint. This preserves Some(0) versus None as well as the payload.
theorem partial_cast {e : Expr} {out : Bounds} (h : Certificate e out)
    (m : Nat) (hm : m < 2^128) (answer : Option Nat) :
    (∃ x, eval e = some x ∧ Fusion.upper x (m+1) answer) ↔
      answer = narrow m (field e) := by
  obtain ⟨he, hx, small⟩ := certified h
  have fits : field e < Fusion.R := Nat.lt_of_le_of_lt hx.2 small
  have hp : Fusion.R < Fusion.P := by decide
  have eq := Fusion.checked_sum m 0 [field e] (by omega) hm (by simpa using fits) answer
  simp only [List.sum_cons,List.sum_nil,Nat.zero_add,Nat.add_zero,
    Nat.mod_eq_of_lt (Nat.lt_trans fits hp),Fusion.add] at eq
  simp [he,eq,narrow]

-- The alternate variant exposes both limbs, so its unreachability is
-- a separate obligation, even for a caller that consumes the high word.
def split (x : Nat) : Sum Nat (Nat × Nat) :=
  if x/2^128 = 0 then .inl (x%2^128) else .inr (x/2^128,x%2^128)

theorem split_narrow {e : Expr} {out : Bounds} (h : Certificate e out) :
    ∃ y, eval e = some y ∧ split (field e) = .inl y := by
  obtain ⟨he,hx,small⟩ := certified h
  have fit := Nat.lt_of_le_of_lt hx.2 small
  exact ⟨_,he,by simp [split,Nat.div_eq_of_lt fit,Nat.mod_eq_of_lt fit]⟩

-- A use as a field value, e.g. appending to an array before the
-- conversion, must receive the same cell regardless of success.
theorem shared {e : Expr} {out : Bounds} (h : Certificate e out)
    (m : Nat) (hm : m < 2^128) (observe : Nat → α) (v : α) (y : Option Nat) :
    (∃ x, eval e = some x ∧ observe x = v ∧ Fusion.upper x (m+1) y) ↔
    observe (field e) = v ∧ y = narrow m (field e) := by
  rw [← partial_cast h m hm]
  simp [(certified h).1]

#print axioms total_cast
#print axioms partial_cast
#print axioms split_narrow
#print axioms shared
end Checked.Region
