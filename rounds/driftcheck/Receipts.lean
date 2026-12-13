namespace Invoice
open Signed Checked.Signed

def shape (h : Int) : Signed.Range := ⟨-h,h-1⟩

local instance (v h a b : Int) : Decidable (Admitted v h a b) := by
  unfold Admitted Success High Low
  split
  · infer_instance
  split <;> infer_instance

def branch (h z a b : Int) : Option Outcome :=
  if Admitted z h a b then
    some (if a≠0 then .value z else if b≠0 then .overflow else .underflow)
  else none

theorem branch_valid (h z a b : Int) (width : 0<h ∧ 2*h≤W)
    (size : -2*h≤z ∧ z<2*h) (ans : Outcome) (valid : branch h z a b=some ans) :
    ans = checked (shape h) z := by
  unfold branch at valid
  split at valid
  · rename_i admitted
    obtain ⟨pass,failed⟩ := (Resolve.branch z h a b width size).mp admitted
    unfold checked shape
    by_cases hi : h≤z
    · have under : ¬ z < -h := by omega
      have ha : a=0 := by omega
      have hb := ((failed ha).1).mpr hi
      simpa [ha,hb,under,show z>h-1 by omega] using valid.symm
    by_cases lo : z < -h
    · have ha : a=0 := by omega
      have hb := ((failed ha).2).mpr lo
      simpa [ha,hb,lo] using valid.symm
    have ha : a≠0 := by omega
    simpa [ha,lo,show ¬z>h-1 by omega] using valid.symm
  · contradiction

-- Only reached comparisons constrain witnesses. The first failure
-- returns immediately and the suffix has no further obligations.
def original (h : Int) (op : Op) (w : Nat → Int × Int) (p : Int) :
    List Int → Option Outcome
  | [] => some (.value p)
  | x::xs => match branch h (Signed.run op p x) (w xs.length).1 (w xs.length).2 with
    | some (.value q) => original h op w q xs
    | fault => fault

theorem accepted (h : Int) (op : Op) (w : Nat → Int × Int) (p : Int)
    (xs : List Int) (width : 0<h ∧ 2*h≤W) (start : inside (shape h) p)
    (bounded : ∀ x ∈ xs, 0≤x ∧ x<h) (ans : Outcome)
    (valid : original h op w p xs=some ans) :
    ans = Drift.check op (shape h) p xs := by
  induction xs generalizing p with
  | nil => simpa [original,Drift.check] using valid.symm
  | cons x xs ih =>
    have term := bounded x (by simp)
    have size : -2*h≤Signed.run op p x ∧ Signed.run op p x<2*h := by
      cases op <;> simp only [inside,shape,Signed.run] at * <;> omega
    rw [original] at valid
    cases e : branch h (Signed.run op p x) (w xs.length).1 (w xs.length).2 with
    | none => simp [e] at valid
    | some a =>
      have correct := branch_valid _ _ _ _ width size a e
      rw [Drift.check, ←correct]
      rw [e] at valid
      cases a with
      | value q =>
        have ok : inside (shape h) q := by
          unfold checked at correct
          split at correct
          · contradiction
          split at correct
          · contradiction
          unfold inside
          simp only [Outcome.value.injEq] at correct
          omega
        exact ih q ok (fun y hy => bounded y (by simp [hy])) valid
      | underflow | overflow => simpa using valid.symm

theorem agreement (h : Int) (op : Op) (w : Nat → Int × Int) (p a b : Int)
    (xs : List Int) (width : 0<h ∧ 2*h≤W) (start : inside (shape h) p)
    (bounded : ∀ x ∈ xs, 0≤x ∧ x<h) (total : 0≤xs.sum ∧ xs.sum<h)
    (left right : Outcome) (before : original h op w p xs=some left)
    (after : branch h (Signed.run op p xs.sum) a b=some right) : left=right := by
  have size : -2*h≤Signed.run op p xs.sum ∧ Signed.run op p xs.sum<2*h := by
    cases op <;> simp only [inside,shape,Signed.run] at * <;> omega
  rw [accepted _ _ _ _ _ width start bounded left before,
      Drift.spine op _ p xs start (fun x hx => (bounded x hx).1),
      branch_valid _ _ _ _ width size right after]

theorem typed_sum (xs : List Int) (m h : Int)
    (small : (xs.length:Int)*m<h) (bounds : ∀ x ∈ xs, 0≤x ∧ x≤m) :
    0≤xs.sum ∧ xs.sum<h := by
  have cap : 0≤xs.sum ∧ xs.sum≤(xs.length:Int)*m := by
    clear small
    induction xs with
    | nil => simp
    | cons x ys ih =>
      have t := bounds x (by simp)
      have q := ih (fun y hy => bounds y (by simp [hy]))
      simp only [List.sum_cons,List.length_cons,Int.natCast_add,Int.natCast_one,Int.add_mul,Int.one_mul]
      omega
  omega

#print axioms branch_valid
#print axioms accepted
#print axioms agreement
#print axioms typed_sum
end Invoice
