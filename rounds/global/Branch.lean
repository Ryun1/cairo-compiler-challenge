-- CASM subset for compiled joins. Frame arguments and AP cells are newest first.
namespace Checked.Branch

inductive Command
  | push (arg : Arg)
  | add (arg : Arg) (n : Nat)
  | jnz (delta : Nat) (arg : Arg)
  | jump (delta : Nat)
  | ret

def Command.render : Command → String
  | .push a => "[ap + 0] = " ++ a.render ++ ", ap++;"
  | .add a n => "[ap + 0] = " ++ a.render ++ " + " ++ toString n ++ ", ap++;"
  | .jnz n a => "jmp rel " ++ toString n ++ " if " ++ a.render ++ " != 0;"
  | .jump n => "jmp rel " ++ toString n ++ ";"
  | .ret => "ret;"

def width : Command → Nat
  | .push (.imm _) | .add .. | .jnz .. | .jump .. => 2
  | _ => 1

-- Relative immediates are offsets in words from the current PC. Refuse
-- jumps into an immediate, backwards targets and falling off the program.
def skip (words : Nat) : List Command → Option (List Command)
  | [] => none
  | c :: rest => if words = 0 then some (c :: rest)
      else if width c ≤ words then skip (words - width c) rest else none

def exec (frame : List Nat) : Nat → List Command → List Nat → Option (List Nat)
  | 0, _, _ | _, [], _ => none
  | _+1, [.ret], stack => some (stack.take 3)
  | _+1, .ret :: _ :: _, _ => none
  | fuel+1, .push a :: rest, stack => do
    exec frame fuel rest ((← a.read frame stack) :: stack)
  | fuel+1, .add a n :: rest, stack => do
    exec frame fuel rest ((((← a.read frame stack) + n) % prime) :: stack)
  | fuel+1, .jnz d a :: rest, stack => do
    if (← a.read frame stack) = 0 then exec frame fuel rest stack
    else exec frame fuel (← skip d (.jnz d a :: rest)) stack
  | fuel+1, .jump d :: rest, stack => do
    exec frame fuel (← skip d (.jump d :: rest)) stack

-- These specifications describe the Cairo source results and return tags.
-- The original u64 checked addition and u32 cast are total on these inputs.
def expected (v n : Nat) := if v + n < 2^64 ∧ v + n < 2^32 then some (v + n) else none

theorem selected (f : Bool) (a : Fin 256) (b : Fin 65536) :
    let v := if f then a.val else b.val
    expected v 513 = some ((v + 513) % prime) := by
  have hp : 2^129 < prime := by decide
  cases f <;> simp only [expected, Bool.false_eq_true, ite_false, ite_true] <;>
    rw [Nat.mod_eq_of_lt (by omega)] <;> simp [show a.val + 513 < 2^64 by omega,
      show b.val + 513 < 2^64 by omega,show a.val + 513 < 2^32 by omega,
      show b.val + 513 < 2^32 by omega]

theorem nested (f g : Bool) (a : Fin 256) (b : Fin 65536) :
    let v := if g then (if f then a.val else b.val) else 80000
    expected v 17 = some ((v + 17) % prime) := by
  have hp : 2^129 < prime := by decide
  intro v
  have upper : v ≤ 80000 := by
    unfold v
    split <;> first | omega | split <;> omega
  unfold expected
  rw [Nat.mod_eq_of_lt (by omega), ite_eq_left (by omega)]

#print axioms selected
#print axioms nested
end Checked.Branch
