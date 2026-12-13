namespace Checked.Returns
open Merge

-- Use the entire list of exits. A represented return must supply the
-- value to both its old wide use and the new arithmetic continuation.
def resume (narrow wide : Bounds) (e : Edge) (extra : List Nat)
    (k : Nat → Nat → List Nat → List Nat → α) : Option α := do
  let (x, old, trace) ← transport narrow wide e
  return k x old extra trace

theorem all_exits (xs : List Edge) (b wide : Bounds)
    (cert : merge xs = some b) (small : fits b wide)
    (typed : ∀ e ∈ xs, inRange e.value e.bounds)
    (e : Edge) (mem : e ∈ xs) (extra : List Nat)
    (k : Nat → Nat → List Nat → List Nat → α) :
    inRange e.value b ∧
    resume b wide e extra k = some (k e.value e.value extra e.effects) := by
  have hx := typed e mem
  have hc := covers xs b cert e mem
  unfold fits at hc small
  unfold inRange at hx ⊢
  have hn : cast b e.value = some e.value := ite_eq_left (by omega)
  have hw : cast wide e.value = some e.value := ite_eq_left (by omega)
  exact ⟨by omega, by simp [resume, transport, hn, hw]⟩

theorem full_width : fits ⟨0,2^128-1⟩ ⟨0,prime-1⟩ := by
  unfold fits prime
  decide +kernel

#print axioms all_exits
#print axioms full_width

-- Fragment with positive relative calls, fixed-size internal returns and
-- typed branch flags. Newly pushed cells come first. On return expose
-- only the result cells. Older callee temporaries and frame metadata
-- are inaccessible in this fragment, so a stray access fails closed.
inductive Op where
  | push (a : Arg)
  | add (a b : Arg)
  | mul (a b : Arg)
  | advance (p : Arg) (offset : Nat)
  | store (v p : Arg) (offset : Nat)
  | branch (delta : Nat) (a : Arg)
  | call (delta : Nat)
  | ret

def Op.render : Op → String
  | .push a => (Instr.copy a).render
  | .add a b => (Instr.add a b).render
  | .mul a b => "[ap + 0] = " ++ a.render ++ " * " ++ b.render ++ ", ap++;"
  | .advance p k => (Instr.add p (.imm k)).render
  | .store v p k => v.render ++ " = [" ++ p.render ++ " + " ++ toString k ++ "];"
  | .branch d a => "jmp rel " ++ toString d ++ " if " ++ a.render ++ " != 0;"
  | .call d => "call rel " ++ toString d ++ ";"
  | .ret => "ret;"

def Op.width : Op → Nat
  | .push (.imm _) | .add _ (.imm _) | .mul _ (.imm _) | .branch .. | .advance .. | .call _ => 2
  | _ => 1

def assemble : List Op → Nat → List (Nat × Op)
  | [], _ => []
  | i::rest, pc => (pc,i) :: assemble rest (pc+i.width)

def listing (code : List Op) :=
  (assemble code 0).map fun (pc,i) => i.render ++ " // " ++ toString pc

abbrev Frames := List (Nat × List Nat)

abbrev Writes := List (Nat × Nat)

def execute (code : List (Nat × Op)) (inner outer : Nat) :
    Nat → Nat → List Nat → List Nat → Frames → Writes → Option (List Nat × Writes)
  | 0, _, _, _, _, _ => none
  | fuel+1, pc, args, stack, frames, writes => do
    let (_, i) ← code.find? (fun e => e.1 == pc)
    let next := pc + i.width
    match i with
    | .push a => execute code inner outer fuel next args ((← a.read args stack)::stack) frames writes
    | .add a b =>
      let x := ((← a.read args stack) + (← b.read args stack)) % prime
      execute code inner outer fuel next args (x::stack) frames writes
    | .mul a b =>
      let x := ((← a.read args stack) * (← b.read args stack)) % prime
      execute code inner outer fuel next args (x::stack) frames writes
    | .advance p k =>
      execute code inner outer fuel next args (((← p.read args stack)+k)::stack) frames writes
    | .store v p k =>
      let addr := (← p.read args stack)+k
      let value ← v.read args stack
      execute code inner outer fuel next args stack frames (writes ++ [(addr,value)])
    | .branch d a =>
      let x ← a.read args stack
      execute code inner outer fuel (if x == 0 then next else pc+d) args stack frames writes
    | .call d => execute code inner outer fuel (pc+d) stack [] ((next,args)::frames) writes
    | .ret =>
      match frames with
      | [] => if stack.length ≥ outer then some (stack.take outer,writes) else none
      | (retPC,saved)::rest => do
        guard (stack.length ≥ inner)
        execute code inner outer fuel retPC saved (stack.take inner) rest writes

def runCode (code : List Op) (args : List Nat) : Option (List Nat) := do
  let (out, writes) ← execute (assemble code 0) 1 3 32 0 args [] [] []
  guard writes.isEmpty
  return out
end Checked.Returns
