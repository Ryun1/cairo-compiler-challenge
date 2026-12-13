-- Appended to ../proof/Arithmetic.lean
namespace Checked.Calls

-- The reachable fragment has one relative call followed by a return, with
-- FP inputs and AP output cells stored in reverse stack order. Unsupported
-- control flow, reads beyond the stack and non-contiguous PCs fail closed.
inductive Cmd where
  | push (x : Arg)
  | add (x y : Arg)
  | call (delta : Nat)
  | ret

def Cmd.render : Cmd → String
  | .push x => (Instr.copy x).render
  | .add x y => (Instr.add x y).render
  | .call d => "call rel " ++ toString d ++ ";"
  | .ret => "ret;"

def Cmd.width : Cmd → Nat
  | .push (.imm _) | .add _ (.imm _) | .call _ => 2
  | _ => 1

abbrev Code := List (Nat × Cmd)

def render (c : Code) : List String :=
  c.map fun (pc,i) => i.render ++ " // " ++ toString pc

def invoke (args : List Nat) :
    Nat → Code → List Nat → Option (List Nat)
  | pc, [(atPC,.ret)], stack =>
    if pc = atPC ∧ stack.length ≥ 7 then some (stack.take 7) else none
  | pc, (atPC,.push a) :: rest, stack => do
    guard (pc = atPC)
    invoke args (pc + (Cmd.push a).width) rest ((← a.read args stack) :: stack)
  | pc, (atPC,.add a b) :: rest, stack => do
    guard (pc = atPC)
    let v := ((← a.read args stack) + (← b.read args stack)) % prime
    invoke args (pc + (Cmd.add a b).width) rest (v :: stack)
  | _, _, _ => none

-- Resolve the call in words, require a bare ret after it. The only
-- accessible callee arguments are the cells pushed by this wrapper.
def entry (args : List Nat) (target : Nat) (callee : Code) :
    Nat → Code → List Nat → Option (List Nat)
  | pc, [(atPC,.call d),(next,.ret)], stack => do
    guard (atPC = pc ∧ pc + d = target ∧ next = pc + 2 ∧ stack.length = 4)
    invoke stack target callee []
  | pc, (atPC,.push a) :: rest, stack => do
    guard (atPC = pc)
    entry args target callee (pc + (Cmd.push a).width) rest ((← a.read args stack) :: stack)
  | _, _, _ => none

def checked (x y : Nat) : Option Nat :=
  if x+y < 2^64 ∧ x+y < 2^32 then some (x+y) else none

def spec (a b c d : Nat) : Option (List Nat) := do
  let ab ← checked a b
  let ac ← checked a c
  let ad ← checked a d
  let bc ← checked b c
  let bd ← checked b d
  let cd ← checked c d
  return [cd,bd,bc,ad,ac,ab,0]

theorem safe {x y : Nat} (a : x < 65536) (b : y < 65536) :
    checked x y = some ((x+y)%prime) := by
  have hp : 2^129 < prime := by decide
  unfold checked
  rw [ite_eq_left (by omega), Nat.mod_eq_of_lt (by omega)]

end Checked.Calls
