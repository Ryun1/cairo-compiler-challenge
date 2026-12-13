-- Append after Signed.lean and Relations.lean.
namespace Linear
open Signed
open Relations (Form Env eval merge merge_ok)

def scale : Op → Int
  | .add => 1
  | .sub => -1

theorem compute (v : Env) (o : Op) (a b : Form) :
    eval v (merge (scale o) a b) = run o (eval v a) (eval v b) := by
  rw [merge_ok]
  cases o <;> simp [scale,run,Int.sub_eq_add_neg]

theorem success (v : Env) (o : Op) (a b : Form) (r : Range) (y : Int)
    (ok : checked r (run o (eval v a) (eval v b)) = .value y) :
    eval v (merge (scale o) a b) = y := by
  rw [compute]
  unfold checked at ok
  split at ok
  · contradiction
  · split at ok
    · contradiction
    · exact Outcome.value.inj ok

theorem reuse (v : Env) (o : Op) (a b w : Form) (r : Range)
    (eq : merge (scale o) a b = w)
    (valid : inside r (eval v w)) :
    checked r (run o (eval v a) (eval v b)) = .value (eval v w) := by
  rw [← compute, eq]
  simp [checked,Int.not_lt.mpr valid.1,Int.not_lt.mpr valid.2]

-- A prior failure has its own trace and never reaches the rewrite.
inductive Result (α β : Type) where
  | failed (trace : α) (fault : β)
  | reached (trace : α) (v : Env)

def resume (p : Result α β) (f : Env → Outcome) : (α × (β ⊕ Outcome)) :=
  match p with
  | .failed log fault => (log,.inl fault)
  | .reached log v => (log,.inr (f v))

theorem preserve (p : Result α β) (o : Op) (a b w : Form) (r : Range)
    (eq : merge (scale o) a b = w)
    (valid : ∀ log v, p = .reached log v → inside r (eval v w)) :
    resume p (fun v => checked r (run o (eval v a) (eval v b))) =
    resume p (fun v => .value (eval v w)) := by
  cases p with
  | failed => rfl
  | reached log v => simp only [resume, reuse v o a b w r eq (valid log v rfl)]

#print axioms Linear.success
#print axioms Linear.preserve
end Linear
