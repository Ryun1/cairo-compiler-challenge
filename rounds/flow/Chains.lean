import Std

namespace Chain

-- A chain has one live intermediate. A step consumes it and one argument
-- which is unchanged on every back edge. Preserve noncommutative argument order.
structure Step (α : Type) where
  op : α → α → α
  parameter : α
  left : Bool

variable {α : Type}

def eval (x : α) : List (Step α) → α
  | [] => x
  | s :: tail =>
    let y := if s.left then s.op x s.parameter else s.op s.parameter x
    eval y tail

-- The emitted caller advances a slot after each binary operation.
def emit (code : List (Step α)) (slot : α) : α :=
  code.foldl (fun v instr =>
    let args := if instr.left then (v, instr.parameter) else (instr.parameter, v)
    instr.op args.1 args.2) slot

theorem ordered (code : List (Step α)) (slot : α) : emit code slot = eval slot code := by
  induction code generalizing slot with
  | nil => rfl
  | cons s tail ih =>
    unfold emit
    rw [List.foldl_cons]
    unfold emit at ih
    rw [ih, eval]
    cases s.left <;> simp

-- Model one unit per operation or argument slot, independent of machine gas.
-- Absorbing one argument per instruction pays for the extra work at entry.
theorem no_extra_work (n iterations : Nat) :
    n + 1 + iterations ≤ n + 1 + iterations * (n + 1) := by
  rw [Nat.mul_add, Nat.mul_one]
  omega

#print axioms ordered
#print axioms no_extra_work
end Chain
