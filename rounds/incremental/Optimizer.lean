import Std

namespace VerifiedScalar

-- Each input represents an immutable, unsigned SSA value with an exclusive upper bound.
abbrev Env := Nat → (bound : Nat) → Option (Fin bound)
def prime : Nat := 2^251 + 17 * 2^192 + 1

inductive Expr
  | input (index bound : Nat)
  | widen (arg : Expr)
  | narrow (bound : Nat) (arg : Expr)
  | mul (a b : Expr)
  | add (a b : Expr)
  | twice (a : Expr)
  deriving DecidableEq

open Expr

-- Effectful calls lie outside this grammar. None represents a rejected value.
def eval (env : Env) : Expr → Option Nat
  | input i n => (env i n).map Fin.val
  | widen a => eval env a
  | narrow n a => do
    let x ← eval env a
    if x < n then some x else none
  | mul a b => do return ((← eval env a) * (← eval env b)) % prime
  | add a b => do return ((← eval env a) + (← eval env b)) % prime
  | twice a => do
    let x ← eval env a
    return (x + x) % prime

-- Recover the SSA source through any number of lossless widenings.
def origin : Expr → Expr
  | widen a => origin a
  | e => e

theorem origin_correct (env : Env) (a : Expr) : eval env (origin a) = eval env a := by
  induction a with
  | widen a ih => exact ih
  | _ => rfl

def cast (n : Nat) (a : Expr) : Expr :=
  match origin a with
  | input i m => if m ≤ n then input i m else narrow n a
  | _ => narrow n a

theorem cast_correct (env : Env) (n : Nat) (a : Expr) :
    eval env (cast n a) = eval env (narrow n a) := by
  have eq := origin_correct env a
  unfold cast
  split
  · rename_i i m h
    split
    · rename_i le
      rw [h] at eq
      simp only [eval, ← eq]
      cases env i m with
      | none => rfl
      | some v => simp [Nat.lt_of_lt_of_le v.isLt le]
    · rfl
  · rfl

def optimize : Expr → Expr
  | input i m => input i m
  | widen a => widen (optimize a)
  | narrow n a => cast n (optimize a)
  | mul a b => mul (optimize a) (optimize b)
  | add a b => if a = b then twice (optimize a) else add (optimize a) (optimize b)
  | twice a => twice (optimize a)

theorem correct (env : Env) (e : Expr) : eval env (optimize e) = eval env e := by
  induction e with
  | input => rfl
  | widen a ih => simp [optimize, eval, ih]
  | narrow n a ih => rw [optimize, cast_correct]; simp only [eval, ih]
  | mul a b ha hb => simp only [optimize, eval, ha, hb]
  | twice a ha => simp only [optimize, eval, ha]
  | add a b ha hb =>
    rw [optimize]
    split
    · subst b
      simp only [eval, ha]
      cases eval env a <;> rfl
    · simp only [eval, ha, hb]

-- An arbitrary state-dependent environment can change on each iteration.
def loop (env : Nat → Env) (body : Expr) : Nat → Option Nat
  | 0 => some 0
  | n+1 => do
    let acc ← loop env body n
    eval (env acc) body

theorem loop_correct (env : Nat → Env) (body : Expr) (n : Nat) :
    loop env (optimize body) n = loop env body n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    simp only [loop, ih, correct]

-- For any nonnegative weights this bounds static expression work. This is
-- independent of instruction selection, runtime path, liveness and gas accounting.
structure Weights where
  check : Nat
  mul : Nat
  add : Nat

def cost (w : Weights) : Expr → Nat
  | input _ _ => 0
  | widen a => cost w a
  | narrow _ a => cost w a + w.check
  | mul a b => cost w a + cost w b + w.mul
  | add a b => cost w a + cost w b + w.add
  | twice a => cost w a + w.add

theorem cast_cost (w : Weights) (n : Nat) (a : Expr) :
    cost w (cast n a) ≤ cost w a + w.check := by
  unfold cast
  split
  · split <;> simp [cost]
  · simp [cost]

theorem no_more_work (w : Weights) (e : Expr) : cost w (optimize e) ≤ cost w e := by
  induction e with
  | input => exact Nat.le_refl _
  | widen a h => exact h
  | narrow n a h => exact Nat.le_trans (cast_cost w n _) (Nat.add_le_add_right h _)
  | twice a h => exact Nat.add_le_add_right h _
  | mul a b ha hb => exact Nat.add_le_add_right (Nat.add_le_add ha hb) _
  | add a b ha hb =>
    rw [optimize]
    split
    · simp only [cost]; omega
    · exact Nat.add_le_add_right (Nat.add_le_add ha hb) _

-- One use can be separated from another by an arbitrary effect, including
-- failure. Only the pure expression with immutable operands is shared.
theorem reuse {State Result : Type} (env : Env) (e : Expr)
    (between : Nat → Option State) (finish : State → Nat → Option Result) :
    (do let x ← eval env e
        let s ← between x
        finish s (← eval env e)) =
    (do let x ← eval env e
        let s ← between x
        finish s x) := by
  cases eval env e <;> rfl

#print axioms reuse
#print axioms no_more_work
#print axioms correct
#print axioms loop_correct
end VerifiedScalar

namespace ScalarCASM

inductive Arg
  | word | x | y | zero | back (index : Nat)

inductive Op
  | plus | times

inductive Instr
  | copy (a : Arg)
  | bin (op : Op) (a b : Arg)
  | ret

-- The external parser proposes instructions. Lean checks the exact original
-- spelling of every line, including addressing, register selection and AP motion.
def argText : Arg → String
  | .word => "[fp + -5]"
  | .x => "[fp + -4]"
  | .y => "[fp + -3]"
  | .zero => "0"
  | .back i => "[ap + -" ++ toString (i+1) ++ "]"

def render : Instr → String
  | .copy a => "[ap + 0] = " ++ argText a ++ ", ap++;"
  | .bin op a b =>
    let sym := match op with
      | .plus => " + "
      | .times => " * "
    "[ap + 0] = " ++ argText a ++ sym ++ argText b ++ ", ap++;"
  | .ret => "ret;"

def readArg (w x y : Nat) (stack : List Nat) : Arg → Option Nat
  | .word => some w
  | .x => some x
  | .y => some y
  | .zero => some 0
  | .back i => stack[i]?

def run (w x y : Nat) : List Instr → List Nat → Option (List Nat)
  | [.ret], stack => some stack
  | .copy a :: tail, stack => do
    let val ← readArg w x y stack a
    run w x y tail (val :: stack)
  | .bin op a b :: tail, stack => do
    let left ← readArg w x y stack a
    let right ← readArg w x y stack b
    let val := match op with
      | .plus => left + right
      | .times => left * right
    run w x y tail ((val % VerifiedScalar.prime) :: stack)
  | _, _ => none

-- Check the builtin-free success ABI. The temporary cells are private.
def returns (w x y : Nat) (code : List Instr) : Option (List Nat) := do
  let stack ← run w x y code []
  return stack.take 3

end ScalarCASM
