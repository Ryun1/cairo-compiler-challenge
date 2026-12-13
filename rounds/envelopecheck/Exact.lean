namespace Updates
open Signed Checked.Signed Invoice

-- Only reached comparisons constrain the hint provider. Successful
-- signed sums and differences permit an explicit pair of valid flags.
theorem witness (h z : Int) (width : 0<h ∧ 2*h≤W)
    (size : -2*h≤z ∧ z<2*h) :
    ∃ a b, branch h z a b = some (checked (shape h) z) := by
  let a : Int := if -h≤z ∧ z<h then 1 else 0
  let b : Int := if h≤z then 1 else 0
  have legal : Admitted z h a b := by
    apply (Resolve.branch z h a b width size).mpr
    unfold a b
    split <;> split <;> omega
  refine ⟨a,b,?_⟩
  have e : branch h z a b = some (if a≠0 then .value z else if b≠0 then .overflow else .underflow) := by
    simp [branch,legal]
  exact e.trans (congrArg some (branch_valid h z a b width size _ e))

theorem unchanged (h : Int) (op : Op) (v w : Nat → Int × Int)
    (xs : List Int) (p : Int) (same : ∀ i<xs.length, v i=w i) :
    original h op v p xs = original h op w p xs := by
  induction xs generalizing p with
  | nil => rfl
  | cons x xs ih =>
    have shorter : ∀ i<xs.length, v i=w i := fun i hi => same i (by simp; omega)
    rw [original,original,same xs.length (by simp)]
    split
    · exact ih _ shorter
    · rfl

theorem next (h : Int) (op : Op) (p x : Int) (start : inside (shape h) p)
    (typed : -h≤x ∧ x<h) :
    -2*h ≤ run op p x ∧ run op p x < 2*h := by
  cases op <;> simp only [inside,shape,run] at * <;> omega

theorem success (h z q : Int) (eq : checked (shape h) z = .value q) :
    inside (shape h) q := by
  unfold checked at eq
  split at eq
  · contradiction
  split at eq
  · contradiction
  simp only [Outcome.value.injEq] at eq
  unfold inside
  omega

-- Permission to pick an accepting trace is equivalent to precisely
-- one source outcome. This includes completeness for the honest hints
-- and soundness for arbitrary field elements used by the branch tests.
theorem exact_source (h : Int) (op : Op) (p : Int)
    (xs : List Int) (width : 0<h ∧ 2*h≤W) (start : inside (shape h) p)
    (typed : ∀ x∈xs, -h≤x ∧ x<h) (ans : Outcome) :
    (∃ w, original h op w p xs = some ans) ↔ ans = Drift.check op (shape h) p xs := by
  induction xs generalizing p with
  | nil => simp [original,Drift.check,eq_comm]
  | cons x xs ih =>
    have valid := next h op p x start (typed x (by simp))
    have rest : ∀ y∈xs, -h≤y ∧ y<h := fun y hy => typed y (by simp [hy])
    constructor
    · rintro ⟨w,accept⟩
      rw [original] at accept
      cases e : branch h (run op p x) (w xs.length).1 (w xs.length).2 with
      | none => simp [e] at accept
      | some v =>
        have correct := branch_valid _ _ _ _ width valid v e
        rw [Drift.check,←correct]
        rw [e] at accept
        cases v with
        | value q => exact (ih q (success _ _ _ correct.symm) rest).mp ⟨w,accept⟩
        | underflow | overflow => simpa using accept.symm
    · intro eq
      obtain ⟨a,b,first⟩ := witness h (run op p x) width valid
      rw [Drift.check] at eq
      cases status : checked (shape h) (run op p x) with
      | value q =>
        rw [status] at eq
        obtain ⟨w,accept⟩ := (ih q (success _ _ _ status) rest).mpr eq
        let v := fun i => if i=xs.length then (a,b) else w i
        refine ⟨v,?_⟩
        have root : v xs.length=(a,b) := by simp [v]
        have suffix : original h op v q xs = some ans := by
          rw [unchanged h op v w xs q (fun i hi => by simp [v,show i≠xs.length by omega]),accept]
        rw [original,root]
        simp only [first,status,suffix]
      | underflow | overflow =>
        refine ⟨fun _ => (a,b),?_⟩
        rw [status] at eq
        rw [original]
        simp [first,status,eq]

-- Prefix enclosure is used once. The remaining argument is about
-- the resource-backed signed checks in the actual instruction model.
theorem same_results (h : Int) (op : Op) (p : Int)
    (xs : List Int) (width : 0<h ∧ 2*h≤W) (start : inside (shape h) p)
    (typed : ∀ x∈xs, -h≤x ∧ x<h) (total : -h≤xs.sum ∧ xs.sum<h)
    (safe : Envelope.enclosed xs) (ans : Outcome) :
    (∃ w, original h op w p xs = some ans) ↔
      (∃ a b, branch h (run op p xs.sum) a b = some ans) := by
  rw [exact_source h op p xs width start typed, Envelope.fuse op _ p xs start safe]
  have size := next h op p xs.sum start total
  constructor
  · intro result
    rw [result]
    exact witness _ _ width size
  · rintro ⟨a,b,eq⟩
    exact branch_valid _ _ a b width size ans eq

#print axioms witness
#print axioms exact_source
#print axioms same_results
end Updates

namespace Updates
open Signed Checked.Signed Invoice

-- Check each mathematical prefix directly for the selected corrections.
-- Never infer a prefix from the sign of the entire list.
def prefixes (p t : Int) : List Int → Prop
  | [] => True
  | x::xs => Envelope.between (p+x) t ∧ prefixes (p+x) t xs

theorem check_prefix (a b : List Int) (p t : Int)
    (here : Envelope.between p t) (safe : prefixes p t (a++b)) :
    Envelope.between (p+a.sum) t := by
  induction a generalizing p with
  | nil => simpa using here
  | cons x a ih =>
    simp only [List.cons_append,prefixes] at safe
    rw [List.sum_cons,←Int.add_assoc]
    exact ih _ safe.1 safe.2

theorem enclose (xs : List Int) (safe : prefixes 0 xs.sum xs) : Envelope.enclosed xs := by
  intro a b e
  subst xs
  have now : Envelope.between 0 (a++b).sum := by unfold Envelope.between; omega
  simpa using check_prefix a b _ _ now safe

-- At the direct endpoint trim the condition is a field zero test,
-- distinct from the checked signed-add hints. It has exactly one
-- exceptional value for each operation. The observed zero trap is
-- covered by the same field injectivity fact.
theorem equality (h v target : Int) (width : 0<h ∧ 2*h≤W)
    (typed : -h≤v ∧ v<h) (bounded : -h≤target ∧ target<h) :
    enc (v-target)=0 ↔ v=target := by
  have exact := injective (v-target) 0 (by omega) (by omega)
  rw [show enc 0 = 0 by decide] at exact
  omega

theorem end_test (h v : Int) (width : 0<h ∧ 2*h≤W)
    (typed : -h≤v ∧ v<h) :
    (enc (v-(h-1))=0 ↔ h≤v+1) ∧ (enc (v-(-h))=0 ↔ v-1< -h) ∧
    (enc v=0 ↔ v=0) := by
  have upper := equality h v (h-1) width typed (by omega)
  have lower := equality h v (-h) width typed (by omega)
  have zero := equality h v 0 width typed (by omega)
  rw [Int.sub_zero] at zero
  omega

#print axioms enclose
#print axioms end_test
end Updates
