namespace Resolve
open Checked.Signed

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

-- The only data operations in these functions are additions and
-- subtractions. Keep the three input coefficients and a constant.
structure Form where
  a : Int
  b : Int
  c : Int
  k : Int
  deriving DecidableEq

def plus (x y : Form) : Form :=
  ⟨x.a+y.a,x.b+y.b,x.c+y.c,x.k+y.k⟩

def minus (x y : Form) : Form :=
  ⟨x.a-y.a,x.b-y.b,x.c-y.c,x.k-y.k⟩

def eval (x : Form) (a b c : Int) := x.a*a+x.b*b+x.c*c+x.k

theorem exactAdd (x y : Form) (a b c : Int) :
    enc (enc (eval x a b c) + enc (eval y a b c)) = enc (eval (plus x y) a b c) := by
  rw [forward]
  congr 1
  simp only [eval,plus,Int.add_mul]
  omega

theorem exactSub (x y : Form) (a b c v : Int) :
    (0 ≤ v ∧ v < P ∧ enc (eval x a b c) = enc (v + enc (eval y a b c))) ↔
      v = enc (eval (minus x y) a b c) := by
  rw [backward]
  have e : eval x a b c - eval y a b c = eval (minus x y) a b c := by
    simp only [eval,minus,Int.sub_mul]
    omega
  rw [e]

inductive Cell where
  | lin (x : Form)
  | rc (i : Int)
  | arr (i : Int)
  | msg (i : Int)
  | hole
  deriving DecidableEq

open Cell
def num (v : Int) := lin ⟨0,0,0,v⟩

def add : Cell → Cell → Option Cell
  | .lin a, .lin b => some (.lin (plus a b))
  | .rc i, .lin ⟨0,0,0,k⟩ => some (.rc (i+k))
  | .arr i, .lin ⟨0,0,0,k⟩ => some (.arr (i+k))
  | .msg i, .lin ⟨0,0,0,k⟩ => some (.msg (i+k))
  | _,_ => none

def sub : Cell → Cell → Option Cell
  | .lin a, .lin b => some (.lin (minus a b))
  | .arr 1, .arr 0 => some (num 1)
  | _,_ => none

abbrev Stack := List Cell
structure State where
  fp : Stack
  bits : List Bool
  stk : Stack := []
  frames : List (Nat × Stack) := []
  checks : Stack := []
  probes : List (Nat × Bool × Form) := []
  direction : Bool := false
  log : Option Cell := none
  error : Option Cell := none
  logged : Bool := false
  allocated : Bool := false

structure Outcome where
  frame : Stack
  checks : Stack
  probes : List (Nat × Bool × Form)
  log : Option Cell
  error : Option Cell
  deriving DecidableEq

def start (flag : Option Int) (bits : List Bool) : State :=
  { fp := (if let some f := flag then [num f] else []) ++
      [lin ⟨0,0,1,0⟩,lin ⟨0,1,0,0⟩,lin ⟨1,0,0,0⟩,rc 0], bits:=bits }

def fp (s : State) (n : Int) :=
  if n ≤ -3 then s.fp[(-3-n).toNat]? else none

def ap (s : State) (n : Int) :=
  if n < 0 then s.stk[(-1-n).toNat]? else none

def put (s : State) (v : Cell) := {s with stk := v::s.stk}

def part (word scale : Int) := word / scale % 65536 - 32768

def store (word : Int) (s : State) : Option State := do
  let d := part word 1
  let a := part word 65536
  let b := part word 4294967296
  if word = instr 18442 0 (-1) b then return put s (← fp s b)
  else if word = copy b then return put s (← ap s b)
  else if word = instr 18474 0 a b then return put s (← add (← fp s a) (← fp s b))
  else if word = instr 18472 0 a b then return put s (← add (← ap s a) (← fp s b))
  else if word = instr 18472 d 0 b then return put s (← sub (← ap s d) (← fp s b))
  else if word = instr 18473 d 0 b then return put s (← sub (← fp s d) (← fp s b))
  else if word = instr 18481 d 0 b then return put s (← sub (← fp s d) (← ap s b))
  else if word = instr 18480 d 0 b then return put s (← sub (← ap s d) (← ap s b))
  else if word = instr 16386 d a b then
    let .rc base ← fp s a | none
    guard (base+b = (s.checks.length:Int))
    let .lin x ← ap s d | none
    return {s with checks:=.lin x::s.checks}
  else if word = instr 16385 d a 0 then
    let .msg 0 ← ap s a | none
    guard (s.allocated && s.error.isNone)
    return {s with error:=some (← fp s d)}
  else if word = instr 16384 d a 0 then
    let .arr 0 ← ap s a | none
    guard (s.logged && s.log.isNone)
    return {s with log:=some (← ap s d)}
  else none

def run (words : Words) (size logSite payload : Nat) :
    Nat → Nat → State → Option Outcome
  | 0, _, _ => none
  | fuel+1, pc, s => do
    let w::tail := words.drop pc | none
    let d := part w 1
    let a := part w 65536
    let step := run words size logSite payload fuel
    if w = ret then
      match s.frames with
      | [] =>
        guard (s.bits.isEmpty && !s.direction && s.logged==s.log.isSome && s.allocated==s.error.isSome)
        return ⟨(s.stk.take size).reverse,s.checks.reverse,s.probes.reverse,s.log,s.error⟩
      | (back,saved)::rest => step back {s with fp:=saved,frames:=rest}
    else if w = instr 4356 0 1 1 then
      let t::_ := tail | none
      guard (2≤t)
      step (pc+t.toNat) {s with fp:=s.stk.take 1,stk:=.hole::.hole::s.stk,frames:=(pc+2,s.fp)::s.frames}
    else if w = lit then
      let n::_ := tail | none
      step (pc+2) (put s (num n))
    else if w = instr 1031 (-1) (-1) 1 then
      let n::_ := tail | none
      guard (0<n ∧ n≤128)
      if pc=logSite then
        guard (n=1 ∧ s.logged=false)
        step (pc+2) (put {s with logged:=true} (.arr 0))
      else if pc=payload then
        guard (n=1 ∧ s.allocated=false)
        step (pc+2) (put {s with allocated:=true} (.msg 0))
      else step (pc+2) {s with stk:=List.replicate n.toNat .hole ++ s.stk}
    else if w = instr 18470 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← fp s a) (num n)))
    else if w = instr 18468 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← ap s a) (num n)))
    else if w = instr 18468 d 0 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← sub (← ap s d) (num n)))
    else if w = instr 263 (-1) (-1) 1 then
      let t::_ := tail | none
      guard (2≤t)
      step (pc+t.toNat) s
    else if w = instr 519 d (-1) 1 then
      let t::_ := tail | none
      let .lin ⟨0,0,0,v⟩ ← fp s d | none
      guard (2≤t ∧ (v=0 ∨ v=1))
      step (pc+(if v=0 then 2 else t.toNat)) s
    else if w = instr 518 (-1) (-1) 1 then
      let t::_ := tail | none
      let .lin ⟨0,0,0,1⟩ ← ap s (-1) | none
      guard (2≤t ∧ s.log.isSome=true)
      step (pc+t.toNat) s
    else if w = instr 2566 0 (-1) 1 then
      let t::_ := tail | none
      let ok::rest := s.bits | none
      guard (2≤t)
      -- The first test reads AP[-1]. Its failure immediately dispatches
      -- a second test on the same value, now at AP[-2]. Keep the PC as
      -- well as the operand, binding this trace to the exact hint map.
      let .lin x ← ap s (if s.direction then -2 else -1) | none
      let probes := (pc,s.direction,x)::s.probes
      let next := {s with bits:=rest,probes,direction:=(!s.direction && !ok)}
      step (pc+(if ok then t.toNat else 2)) (put next .hole)
    else step (pc+1) (← store w s)

#print axioms exactAdd
#print axioms exactSub
end Resolve

namespace Resolve
open Checked.Signed

-- Each observed RC form is a source expression plus its signed branch bias.
theorem bias (a b c x y z k : Int) :
    eval ⟨a,b,c,k⟩ x y z = eval ⟨a,b,c,0⟩ x y z + k := by
  simp [eval]

-- Connect each success/failure signature to the actual signed outcome,
-- allowing arbitrary field witnesses for both tests.
theorem branch (v h a b : Int) (width : 0<h ∧ 2*h≤W)
    (both : -2*h≤v ∧ v<2*h) :
    Admitted v h a b ↔
      ((a≠0 ↔ -h≤v ∧ v<h) ∧ (a=0 → (b≠0 ↔ h≤v) ∧ (b=0 ↔ v < -h))) := by
  obtain ⟨ok,lo,hi⟩ := paths v h width both
  unfold Admitted
  by_cases x : a=0 <;> by_cases y : b=0 <;>
    simp [x,y,ok,lo,hi] <;> omega

#print axioms bias
#print axioms branch
end Resolve
