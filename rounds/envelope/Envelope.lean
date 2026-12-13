-- Load after Signed.lean and Drift.lean.
namespace Envelope
open Signed

-- Every prefix lies between zero and the entire update. The order
-- may depend on the input. A strict excursion outside is prohibited.
def between (p e : Int) := (0 ≤ p ∧ p ≤ e) ∨ (e ≤ p ∧ p ≤ 0)
def enclosed (xs : List Int) :=
  ∀ a b : List Int, a ++ b = xs → between a.sum xs.sum

-- Forward and reverse scans prove the same sign for every prefix
-- and suffix, without assuming the signs of individual updates.
theorem scans (xs : List Int)
    (h : ∀ a b : List Int, a ++ b = xs →
       (0 ≤ a.sum ∧ 0 ≤ b.sum) ∨ (a.sum ≤ 0 ∧ b.sum ≤ 0)) :
    enclosed xs := by
  intro a b split
  specialize h a b split
  rw [← split, List.sum_append]
  unfold between
  omega

theorem endpoints (lo hi x y a b : Int)
    (left : lo ≤ x ∧ x ≤ hi) (right : a ≤ y ∧ y ≤ b)
    (scan : (0 ≤ lo ∧ 0 ≤ a) ∨ (hi ≤ 0 ∧ b ≤ 0)) :
    (0 ≤ x ∧ 0 ≤ y) ∨ (x ≤ 0 ∧ y ≤ 0) := by omega

theorem repeat_value (xs : List Int) (v : Int) (h : ∀ x ∈ xs, x = v) :
    xs.sum = (xs.length : Int) * v := by
  induction xs with
  | nil => simp
  | cons a l ih =>
    rw [List.sum_cons, h a (by simp), ih (fun x hx => h x (by simp [hx]))]
    simp [Int.add_mul,Int.add_comm]

theorem repeated (xs : List Int) (v : Int) (h : ∀ x ∈ xs, x = v) :
    enclosed xs := by
  apply scans
  intro a b e
  subst xs
  rw [repeat_value a v (fun x hx => h x (by simp [hx])),
      repeat_value b v (fun x hx => h x (by simp [hx]))]
  by_cases pos : 0 ≤ v
  · exact Or.inl ⟨Int.mul_nonneg (by omega) pos,Int.mul_nonneg (by omega) pos⟩
  · right
    constructor
    · have q := Int.mul_nonneg (Int.natCast_nonneg a.length) (show 0 ≤ -v by omega)
      rw [Int.mul_neg] at q
      omega
    · have q := Int.mul_nonneg (Int.natCast_nonneg b.length) (show 0 ≤ -v by omega)
      rw [Int.mul_neg] at q
      omega

theorem combine (op : Op) (x y z : Int) :
    run op (run op x y) z = run op x (y + z) := by
  cases op <;> simp only [run] <;> omega

-- Even if the first overflow occurred strictly before the end, its
-- direction is forced by that prefix and the final mathematical sum.
theorem fault (op : Op) (r : Range) (x p e : Int)
    (start : inside r x) (middle : between p e)
    (bad : ¬ inside r (run op x p)) :
    checked r (run op x p) = checked r (run op x e) := by
  by_cases low : run op x p < r.lo
  · have final : run op x e < r.lo := by
      cases op <;> simp only [inside,between,run] at * <;> omega
    simp [checked,low,final]
  · have bounds : run op x p > r.hi ∧ run op x e > r.hi ∧ ¬ run op x e < r.lo := by
      cases op <;> simp only [inside,between,run] at * <;> omega
    simp [checked,low,bounds.1,bounds.2.1,bounds.2.2]

theorem atPrefix (op : Op) (r : Range) (x : Int) (s : List Int)
    (start : inside r x) (safe : enclosed s)
    (xs pre : List Int) (e : pre ++ xs = s) (prior : inside r (run op x pre.sum)) :
    Drift.check op r (run op x pre.sum) xs = checked r (run op x s.sum) := by
  induction xs generalizing pre with
  | nil =>
    simp only [List.append_nil] at e
    -- The empty suffix can only be reached after a successful prefix.
    subst pre
    simp [Drift.check,checked,Int.not_lt.mpr prior.1, Int.not_lt.mpr prior.2]
  | cons a xs ih =>
    let next := pre ++ [a]
    have eq : next ++ xs = s := by simp [next,e]
    have add : run op (run op x pre.sum) a = run op x next.sum := by
      simp [next,combine]
    rw [Drift.check,add]
    by_cases ok : inside r (run op x next.sum)
    · rw [show checked r (run op x next.sum) = .value (run op x next.sum) by
            simp [checked, Int.not_lt.mpr ok.1, Int.not_lt.mpr ok.2]]
      exact ih next eq ok
    · have f := fault op r x next.sum s.sum start (safe next xs eq) ok
      rw [← f]
      unfold inside at ok
      by_cases low : run op x next.sum < r.lo
      · simp [checked,low]
      · have high : run op x next.sum > r.hi := by omega
        simp [checked,low,high]

theorem fuse (op : Op) (r : Range) (x : Int) (s : List Int)
    (start : inside r x) (safe : enclosed s) :
    Drift.check op r x s = checked r (run op x s.sum) := by
  have h := atPrefix op r x s start safe s [] (by simp) (by cases op <;> simpa [run] using start)
  cases op <;> simpa [run] using h

#print axioms Envelope.fuse
#print axioms Envelope.scans
#print axioms Envelope.repeated
#print axioms Envelope.repeat_value
end Envelope

namespace Envelope
open Signed

-- A constant may cross a runtime operand only inside the mathematical
-- subtotal. Check the original sequence before doing so.
-- Tags distinguish two equal integers if just one is a literal.
def eval (xs : List (Bool × Int)) := (xs.map Prod.snd).sum
theorem tagged (xs : List (Bool × Int)) :
    eval xs = eval (xs.filter (fun x => !x.1)) + eval (xs.filter Prod.fst) := by
  unfold eval
  induction xs with
  | nil => simp
  | cons x xs ih =>
    cases x with
    | mk b a => cases b <;> simp [ih] <;> omega

theorem regroup (op : Op) (r : Range) (x : Int) (xs : List (Bool × Int))
    (start : inside r x) (safe : enclosed (xs.map Prod.snd)) :
    Drift.check op r x (xs.map Prod.snd) =
      checked r (run op x (eval (xs.filter (fun z => !z.1)) + eval (xs.filter Prod.fst))) := by
  rw [fuse op r x _ start safe, ← tagged]
  rfl

theorem scale (op : Op) (r : Range) (x v : Int) (s : List Int)
    (start : inside r x) (h : ∀ y ∈ s, y = v) :
    Drift.check op r x s = checked r (run op x (v * (s.length : Int))) := by
  rw [fuse op r x s start (repeated s v h),repeat_value s v h,Int.mul_comm]

#print axioms Envelope.regroup
#print axioms Envelope.scale
end Envelope
