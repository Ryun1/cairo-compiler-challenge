-- Append after Linear.lean. No assumption that the original source
-- operands independently fit a smaller type.
namespace Residual
open Signed Linear Relations

theorem replacement (s t : Op) (a b x y : Form)
    (l r w dst : Range) (v : Env)
    (eq : merge (scale s) a b = merge (scale t) x y)
    (cert : certificate t l r w dst)
    (left : inside l (eval v x)) (right : inside r (eval v y)) :
    checked dst (run s (eval v a) (eval v b)) =
      .value (run t (eval v x) (eval v y)) := by
  rw [← compute,eq,compute]
  exact (step t l r w dst _ _ cert left right).2

theorem regions (p : Result α β) (s t : Op) (a b x y : Form)
    (l r w dst : Range) (eq : merge (scale s) a b = merge (scale t) x y)
    (cert : certificate t l r w dst)
    (typed : ∀ log v, p = .reached log v → inside l (eval v x) ∧ inside r (eval v y)) :
    resume p (fun v => checked dst (run s (eval v a) (eval v b))) =
    resume p (fun v => .value (run t (eval v x) (eval v y))) := by
  cases p with
  | failed => rfl
  | reached log v =>
    obtain ⟨hx,hy⟩ := typed log v rfl
    simp only [resume,replacement s t a b x y l r w dst v eq cert hx hy]

#print axioms Residual.replacement
#print axioms Residual.regions
end Residual
