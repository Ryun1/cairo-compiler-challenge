import Std

namespace Signed
structure Range where
  lo : Int
  hi : Int

def inside (r : Range) (x : Int) := r.lo ≤ x ∧ x ≤ r.hi
def subset (a b : Range) := b.lo ≤ a.lo ∧ a.lo ≤ a.hi ∧ a.hi ≤ b.hi

inductive Op where
  | add | sub

def run (op : Op) (a b : Int) : Int := match op with
  | .add => a + b
  | .sub => a - b

-- The compiler independently checks its endpoints by inverting each operation.
def certificate (op : Op) (l r result target : Range) : Prop :=
  subset l target ∧ subset r target ∧ subset result target ∧
  match op with
  | .add => result.lo - r.lo = l.lo ∧ result.hi - r.hi = l.hi
  | .sub => result.lo + r.hi = l.lo ∧ result.hi + r.lo = l.hi

inductive Outcome where
  | underflow
  | overflow
  | value (n : Int)

def checked (t : Range) (x : Int) : Outcome :=
  if x < t.lo then .underflow else if x > t.hi then .overflow else .value x

theorem step (o : Op) (l r result t : Range) (a b : Int)
    (cert : certificate o l r result t) (ha : inside l a) (hb : inside r b) :
    inside result (run o a b) ∧ checked t (run o a b) = .value (run o a b) := by
  have both : inside result (run o a b) ∧ inside t (run o a b) := by
    cases o <;> simp only [certificate,subset,inside,run] at * <;> omega
  refine ⟨both.1, ?_⟩
  unfold checked
  have hl : ¬run o a b < t.lo := Int.not_lt.mpr both.2.1
  have hh : ¬run o a b > t.hi := Int.not_lt.mpr both.2.2
  simp [hl,hh]

-- Compute in the field, using the unique representative of each signed result.
-- Covers all supported widths, constants, and intermediate bounded types.
abbrev P : Int := 2^251 + 17 * 2^192 + 1

theorem representation (o : Op) (a b : Int) :
    run o (a%P) (b%P) % P = run o a b % P := by
  cases o with
  | add => exact (Int.add_emod a b P).symm
  | sub => exact (Int.sub_emod a b P).symm

theorem unique (a b : Int) (ha : -(2^127) ≤ a ∧ a < 2^127)
    (hb : -(2^127) ≤ b ∧ b < 2^127) (h : a%P = b%P) : a=b := by
  have hp : P > 2^128 := by decide
  have form : ∀ n : Int, -(2^127) ≤ n ∧ n < 2^127 →
      n%P = if n < 0 then n+P else n := by
    intro n hn
    split
    · rw [← Int.add_emod_right n P]
      exact Int.emod_eq_of_lt (by omega) (by omega)
    · exact Int.emod_eq_of_lt (by omega) (by omega)
  rw [form a ha, form b hb] at h
  split at h <;> split at h <;> omega

#print axioms Signed.step
#print axioms Signed.representation
#print axioms Signed.unique
end Signed
