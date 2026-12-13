import Std

namespace Flow

-- After SSA renaming every incoming edge supplies the value in its own type.
-- A widening is the identity on Nat. The downcast compares with an exclusive bound.
def checked (bound x : Nat) := if x < bound then some x else none

theorem join_cast {Edge : Type} (bound : Nat) (width : Edge → Nat)
    (input : (e : Edge) → Fin (width e)) (allFit : ∀ e, width e ≤ bound)
    (chosen : Edge) :
    checked bound (input chosen) = some (input chosen).val := by
  simp [checked, Nat.lt_of_lt_of_le (input chosen).isLt (allFit chosen)]

-- Omitting a predecessor invalidates the rule.
example : checked (2^32) (2^32) = none := by decide

-- Each edge has already renamed the operands and the result to the same slots.
theorem join_reuse {Edge α β : Type} (op : α → α → α)
    (left right result : Edge → α) (valid : ∀ e, result e = op (left e) (right e))
    (chosen : Edge) (rest : α → β) :
    rest (op (left chosen) (right chosen)) = rest (result chosen) := by
  rw [valid]

def p : Nat := 2^251 + 17 * 2^192 + 1
theorem swap_add (x y : Nat) : (x+y) % p = (y+x) % p := by rw [Nat.add_comm]
theorem swap_mul (x y : Nat) : (x*y) % p = (y*x) % p := by rw [Nat.mul_comm]

-- The result records the ordered trace and either a return, failure or fuel exhaustion.
-- The hidden operand(s) cannot be inspected except via the total operation.
inductive Next (σ ρ : Type) where
  | recur (state : σ)
  | finish (result : Option ρ)

variable {α σ ρ ε : Type}
abbrev Body (α σ ρ ε : Type) := σ → α → List ε × Next σ ρ

def original (body : Body α σ ρ ε) (op : α → α → α) (x y : α) :
    Nat → σ → List ε × Option (Option ρ)
  | 0, _ => ([], none)
  | n+1, s =>
    match body s (op x y) with
    | (events, .finish r) => (events, some r)
    | (events, .recur next) =>
      let tail := original body op x y n next
      (events ++ tail.1, tail.2)

def hoisted (body : Body α σ ρ ε) (value : α) :
    Nat → σ → List ε × Option (Option ρ)
  | 0, _ => ([], none)
  | n+1, s =>
    match body s value with
    | (events, .finish r) => (events, some r)
    | (events, .recur next) =>
      let tail := hoisted body value n next
      (events ++ tail.1, tail.2)

theorem hoist_correct (body : Body α σ ρ ε) (op : α → α → α) (x y : α)
    (n : Nat) (s : σ) :
    original body op x y n s = hoisted body (op x y) n s := by
  induction n generalizing s with
  | zero => rfl
  | succ n ih => simp only [original, hoisted, ih]

#print axioms join_cast
#print axioms join_reuse
#print axioms hoist_correct
end Flow
