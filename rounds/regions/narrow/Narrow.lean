-- Loaded after the full-word debit lemmas. All amounts are unsigned.
namespace Narrow
open Region Wide Word Debit

def checked (a charge : Nat) : Option Nat :=
  if charge ≤ a then some (a-charge) else none

theorem exact (a : Nat) (xs : List Nat) :
    checked a xs.sum = Subtotal.sequential a xs := by
  rw [Subtotal.checked_sub]
  rfl

theorem first_error (a : Nat) (xs ys : List Nat)
    (fail : Subtotal.sequential a xs = none) : checked a (xs++ys).sum = none := by
  rw [Subtotal.checked_sub] at fail
  simp only [checked,List.sum_append]
  split at fail
  · contradiction
  · rw [ite_eq_right (by omega)]

-- Every typed subtotal is computed with the exact inclusive Sierra
-- result interval. A sequence of up to 256 u8..u64 charges fits u128.
theorem typed_bound (xs : List Nat) (ok : ∀ x ∈ xs, x < 2^64) :
    xs.sum + xs.length ≤ 2^64 * xs.length := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    have head := ok x (by simp)
    have tail := ih (fun y h => ok y (by simp [h]))
    simp only [List.sum_cons,List.length_cons,Nat.mul_succ]
    omega

theorem typed_safe (xs : List Nat) (ok : ∀ x ∈ xs, x < 2^64) (cap : xs.length ≤ 256) :
    xs.sum < R := by
  have bound := typed_bound xs ok
  simp only [R,Nat.reducePow] at *
  omega

-- The bounded add constraint is a field equation, with no wrapping
-- on any prefix. The retained subtraction observes a zero high limb.
theorem typed (a : Nat) (xs : List Nat) (ok : ∀ x ∈ xs, x < 2^64) (cap : xs.length ≤ 256) :
    stream xs < R ∧ checked a (stream xs + R*0) = Subtotal.sequential a xs := by
  have safe := typed_safe xs ok cap
  have prime : R < P := by decide
  rw [stream_exact _ (by omega),Nat.mul_zero,Nat.add_zero,exact]
  exact ⟨safe,rfl⟩

-- A charge may be a full low limb. Its subtotal can now exceed R,
-- but its quotient always fits a second limb.
theorem field_bound (xs : List Nat) (ok : ∀ x ∈ xs, x < R) (cap : xs.length ≤ 256) :
    xs.sum < P ∧ xs.sum < M := by
  have bound := stream_bound xs ok
  have limit := Nat.mul_le_mul_left R cap
  have hp : R*256 < P := by decide
  have hm : R*256 < M := by decide
  omega

def run (a : Nat) (xs : List Nat) (out : Option Nat) : Prop :=
  ∃ q r, LowSplit (stream xs) q r ∧ out = checked a (r + R*q)

theorem field (a : Nat) (xs : List Nat) (ok : ∀ x ∈ xs, x < R)
    (cap : xs.length ≤ 256) (out : Option Nat) :
    run a xs out ↔ out = Subtotal.sequential a xs := by
  obtain ⟨small,_⟩ := field_bound xs ok cap
  unfold run
  rw [stream_exact _ small, ← exact]
  constructor
  · rintro ⟨q,r,ls,e⟩
    obtain ⟨v,_⟩ := (Word.low_exact _ _ _ small).mp ls
    rw [e,Nat.add_comm r,Nat.mul_comm R,← v]
  · intro e
    exact ⟨xs.sum/R,xs.sum%R,Word.low_exists _ small,by rwa [Nat.mod_add_div]⟩

#print axioms Narrow.first_error
#print axioms Narrow.typed
#print axioms Narrow.field_bound
#print axioms Narrow.field
end Narrow

namespace Narrow
open Region

-- Executable two-limb model of the retained core subtraction. The
-- typed path specializes q=0 and only tests h on a low borrow.
def limbs (lo hi r q : Nat) : Option Nat :=
  if q > hi then none
  else if r ≤ lo then some ((lo-r) + R*(hi-q))
  else if hi-q = 0 then none
  else some ((lo+R-r) + R*(hi-q-1))

theorem limbs_exact (lo hi r q : Nat) (ha : lo < R) (hr : r < R) :
    limbs lo hi r q = checked (lo+R*hi) (r+R*q) := by
  unfold limbs checked
  simp only [R,Nat.reducePow] at *
  split
  · rw [ite_eq_right (by omega)]
  split
  · rw [ite_eq_left (by omega)]
    congr 1
    omega
  split
  · rw [ite_eq_right (by omega)]
  · rw [ite_eq_left (by omega)]
    congr 1
    omega

-- Characterize each hinted wrapped difference by its field equation
-- and the single selected range check. The wrong branch cannot fit.
def difference (x y residue : Nat) (borrow : Bool) : Prop :=
  residue < Region.P ∧ x = (residue+y)%Region.P ∧
  (if borrow then (residue+R)%Region.P else residue) < R

theorem difference_exact (x y z : Nat) (hx : x < R) (hy : y < R) (b : Bool) :
    difference x y z b ↔
    if b then x < y ∧ z = x + P - y ∧ (z+R)%P = x + R - y
         else y ≤ x ∧ z = x - y := by
  have cap : R+R < P := by decide
  unfold difference
  cases b <;> simp only [Bool.false_eq_true, ite_false, ite_true]
  · constructor
    · rintro ⟨_,eq,small⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      omega
    · rintro ⟨_,eq⟩
      rw [Nat.mod_eq_of_lt (by omega)]
      omega
  · constructor
    · rintro ⟨hz,eq,small⟩
      have bound : P ≤ z+R := by
        apply Classical.byContradiction
        intro h
        rw [Nat.mod_eq_of_lt (by omega)] at small
        omega
      have wrap : P ≤ z+y := by
        apply Classical.byContradiction
        intro h
        rw [Nat.mod_eq_of_lt (by omega)] at eq
        omega
      rw [Nat.mod_eq_sub_mod wrap,Nat.mod_eq_of_lt (by omega)] at eq
      rw [Nat.mod_eq_sub_mod bound,Nat.mod_eq_of_lt (by omega)]
      omega
    · rintro ⟨_,eq,rem⟩
      rw [Nat.mod_eq_sub_mod (show P ≤ z+y by omega),Nat.mod_eq_of_lt (by omega),rem]
      omega

#print axioms Narrow.limbs_exact
#print axioms Narrow.difference_exact
end Narrow
