import Std

namespace Tail

-- The carrier V can represent any typed Cairo value. The threaded state
-- S can include the entire ordered trace of effects. α records an
-- application error or an early return. No purity or total-success
-- assumption on individual operations is required.
inductive Outcome (V S α : Type) where
  | ret (values : List V) (state : S)
  | stop (result : α) (state : S)

inductive Action (V S α : Type) where
  | bind (values : List V) (state : S)
  | stop (result : α) (state : S)

inductive Branch (V S α : Type) where
  | left (values : List V) (state : S)
  | right (values : List V) (state : S)
  | stop (result : α) (state : S)

abbrev Op (V S α : Type) := List V → S → Action V S α
abbrev Guard (V S α : Type) := List V → S → Branch V S α

-- A tree-shaped continuation with no outward CFG edges other than
-- returns or stops. A direct recursive call is an ordinary operation.
inductive Term (ι V S α : Type) where
  | ret (args : List ι)
  | step (op : Op V S α) (args dst : List ι) (next : Term ι V S α)
  | matchTwo (test : Guard V S α) (args x y : List ι)
      (l r : Term ι V S α)

variable {ι κ V S α : Type} (ρ : ι → κ)

def clone : Term ι V S α → Term κ V S α
  | .ret xs => .ret (xs.map ρ)
  | .step op xs dst next => .step op (xs.map ρ) (dst.map ρ) (clone next)
  | .matchTwo test xs x y l r =>
      .matchTwo test (xs.map ρ) (x.map ρ) (y.map ρ) (clone l) (clone r)

-- Distinct input slots can share a source variable. Only fresh local
-- definitions need singleton fibers. A read-only alias is safe.
def fresh (xs : List ι) :=
  ∀ x ∈ xs, ∀ i, ρ i = ρ x → i = x

def valid : Term ι V S α → Prop
  | .ret _ => True
  | .step _ _ dst next => fresh ρ dst ∧ valid next
  | .matchTwo _ _ x y l r => fresh ρ x ∧ fresh ρ y ∧ valid l ∧ valid r

variable [DecidableEq ι] [DecidableEq κ]

def assign : List ι → List V → (ι → V) → (ι → V)
  | x::xs, v::vs, env => assign xs vs (fun i => if i=x then v else env i)
  | _, _, env => env

def run : Term ι V S α → (ι → V) → S → Outcome V S α
  | .ret args, env, s => .ret (args.map env) s
  | .step op args dst next, env, s =>
      match op (args.map env) s with
      | .bind vs t => run next (assign dst vs env) t
      | .stop a t => .stop a t
  | .matchTwo test args x y l r, env, s =>
      match test (args.map env) s with
      | .left vs t => run l (assign x vs env) t
      | .right vs t => run r (assign y vs env) t
      | .stop a t => .stop a t

theorem update (xs : List ι) (h : fresh ρ xs) (vs : List V) (env : κ → V) :
    assign xs vs (env ∘ ρ) = (assign (xs.map ρ) vs env) ∘ ρ := by
  induction xs generalizing vs env with
  | nil => rfl
  | cons x xs ih =>
    cases vs with
    | nil => rfl
    | cons v vs =>
      have hx := h x (by simp)
      have rest : fresh ρ xs := fun y hy => h y (by simp [hy])
      have eq : (fun i => if i=x then v else (env ∘ ρ) i) =
          (fun k => if k=ρ x then v else env k) ∘ ρ := by
        funext i
        have test : (ρ i = ρ x) ↔ i=x := ⟨hx i,congrArg ρ⟩
        simp [Function.comp,test]
      simp only [assign,List.map_cons,eq]
      exact ih rest _ _

-- A predecessor goto supplies each join variable from its incoming
-- operand. This is composition env ∘ ρ. Cloning replaces those reads
-- directly, renames local definitions and leaves other inputs alone.
theorem same (p : Term ι V S α) (ok : valid ρ p) (env : κ → V) (s : S) :
    run p (env ∘ ρ) s = run (clone ρ p) env s := by
  induction p generalizing env s with
  | ret => simp only [run,clone,List.map_map]
  | step op args dst next ih =>
    obtain ⟨freshDst,h⟩ := ok
    simp only [run,clone,List.map_map]
    cases op (args.map (env ∘ ρ)) s with
    | stop => rfl
    | bind vs t =>
      simp only [update ρ _ freshDst]
      exact ih h _ _
  | matchTwo test args x y l r il ir =>
    obtain ⟨fx,fy,hl,hr⟩ := ok
    simp only [run,clone,List.map_map]
    cases test (args.map (env ∘ ρ)) s with
    | stop => rfl
    | left vs t =>
      simp only [update ρ _ fx]
      exact il hl _ _
    | right vs t =>
      simp only [update ρ _ fy]
      exact ir hr _ _

#print axioms Tail.same
end Tail
