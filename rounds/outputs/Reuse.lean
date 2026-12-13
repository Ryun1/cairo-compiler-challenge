namespace Reuse

-- A dominating, total call can be shared across an arbitrary effectful
-- continuation. The vector of results is immutable. Nothing is assumed
-- about the world after the first consumer, including early exits.
variable {A B C World Value : Type}

def twice (f : A → B → C) (a : A) (b : B) (w : World)
    (effect : C → World → Except Value World) (finish : C → World → Value) :=
  match effect (f a b) w with
  | .error v => v
  | .ok w' => finish (f a b) w'

def once (outputs : C) (w : World)
    (effect : C → World → Except Value World) (finish : C → World → Value) :=
  match effect outputs w with
  | .error v => v
  | .ok w' => finish outputs w'

theorem dominates (f : A → B → C) (a : A) (b : B) (w : World)
    (effect : C → World → Except Value World) (finish : C → World → Value) :
    twice f a b w effect finish = once (f a b) w effect finish := by
  rfl

def bits (x y : Nat) := (x &&& y, x ^^^ y, x ||| y)
theorem symmetric (x y : Nat) : bits x y = bits y x := by
  simp only [bits, Nat.and_comm x y, Nat.xor_comm x y, Nat.or_comm x y]

def split (x d : Nat) := (x/d,x%d)
theorem routed (x d : Nat) (nz : 0 < d) :
    (split x d).2 + d * (split x d).1 = x ∧ (split x d).2 < d :=
  ⟨Nat.mod_add_div x d, Nat.mod_lt x nz⟩

-- Commuting inputs or permuting output slots is observably wrong.
example : split 7 3 ≠ split 3 7 := by decide
example : bits 7 3 ≠ (7 ^^^ 3,7 &&& 3,7 ||| 3) := by decide
#print axioms symmetric
#print axioms routed
end Reuse
