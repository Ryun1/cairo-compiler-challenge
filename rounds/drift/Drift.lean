-- Append to Signed.lean. Every accepted region has at most one
-- unrestricted operand in the expanded expression. Sharing duplicates
-- uses and therefore must be accounted for on both edges.
namespace Drift
open Signed

def stable (r : Range) (p q : Int) : Prop := r.lo ≤ p ∧ p ≤ r.hi ∧ 0 ≤ q ∧ q ≤ r.hi

theorem subtotal (r : Range) (a b : Int) (zero : r.lo ≤ 0)
    (a0 : 0 ≤ a) (b0 : 0 ≤ b) (endOk : a+b ≤ r.hi) :
    inside r a ∧ inside r b ∧ inside r (a+b) := by
  unfold inside
  omega

-- Any earlier value on the path through p is a smaller
-- displacement in the same direction.
theorem interior (op : Op) (r : Range) (p q t : Int)
    (bound : stable r p q) (part : 0 ≤ t ∧ t ≤ q)
    (final : inside r (run op p q)) : inside r (run op p t) := by
  cases op <;> simp only [inside,run,stable] at * <;> omega

def check (op : Op) (r : Range) (p : Int) : List Int → Outcome
  | [] => .value p
  | x::xs => match checked r (run op p x) with
    | .value y => check op r y xs
    | fault => fault

-- The trace of already evaluated guards is arbitrary. Nothing inside
-- the region is observable except the first fault or final value.
theorem spine (op : Op) (r : Range) (p : Int) (xs : List Int)
    (valid : inside r p) (pos : ∀ x ∈ xs, 0 ≤ x) :
    check op r p xs = checked r (run op p xs.sum) := by
  induction xs generalizing p with
  | nil =>
    cases op <;> simp [check,checked,run,Int.not_lt.mpr valid.1,Int.not_lt.mpr valid.2]
  | cons x xs ih =>
    have nonneg : ∀ y ∈ xs, 0 ≤ y := fun y hy => pos y (by simp [hy])
    have hx := pos x (by simp)
    have hsum : 0 ≤ xs.sum := by
      clear ih hx pos
      induction xs with
      | nil => simp
      | cons a more inner =>
        have ha := nonneg a (by simp)
        have hs := inner fun y hy => nonneg y (by simp [hy])
        rw [List.sum_cons]
        omega
    rw [check,List.sum_cons]
    by_cases h : inside r (run op p x)
    · rw [show checked r (run op p x) = .value (run op p x) by
            simp [checked,Int.not_lt.mpr h.1, Int.not_lt.mpr h.2]]
      change check op r (run op p x) xs = _
      rw [ih _ h nonneg]
      congr 1
      cases op <;> simp only [run] <;> omega
    · cases op <;> simp only [run,inside] at *
      · have h1 : ¬ p+x < r.lo := by omega
        have h2 : ¬ p+(x+xs.sum) < r.lo := by omega
        have h3 : p+x > r.hi := by omega
        have h4 : p+(x+xs.sum) > r.hi := by omega
        simp [checked,h1,h2,h3,h4]
      · have h1 : p-x < r.lo := by omega
        have h2 : p-(x+xs.sum) < r.lo := by omega
        simp [checked,h1,h2]

#print axioms Drift.subtotal
#print axioms Drift.interior
#print axioms Drift.spine
end Drift
