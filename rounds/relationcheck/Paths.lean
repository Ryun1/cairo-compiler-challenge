namespace Resolve
open Checked.Signed

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

-- Affine arithmetic with up to three independent inputs and a constant.
-- Scaling permits a repeated input to be represented by one immediate.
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

def scale (x : Form) (n : Int) : Form := ⟨x.a*n,x.b*n,x.c*n,x.k*n⟩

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

theorem exactScale (x : Form) (n a b c : Int) :
    enc (enc (eval x a b c) * enc n) = enc (eval (scale x n) a b c) := by
  apply Eq.trans (b := enc (eval x a b c * n)) (Int.mul_emod _ _ _).symm
  congr 1
  simp only [eval,scale,Int.add_mul,Int.mul_assoc,Int.mul_comm n a,
    Int.mul_comm n b,Int.mul_comm n c]

-- Concrete domains must explicitly opt into each extra operation.
-- Multiplication by two variable operands stays unavailable to Form.
class Scalars (α : Type) where
  constant : Int → α
  asInt : α → Option Int
  add : α → α → α
  sub : α → α → α
  product : Nat → Nat → Option α
  immediate : α → Int → Option α := fun _ _ => none

instance : Scalars Form where
  constant n := ⟨0,0,0,n⟩
  asInt
    | ⟨0,0,0,n⟩ => some n
    | _ => none
  add := plus
  sub := minus
  product _ _ := none
  immediate x n := some (scale x n)

inductive Cell (α : Type) where
  | lin (x : α)
  | factor (n : Nat)
  | rc (i : Int)
  | arr (i : Int)
  | msg (i : Int)
  | hole
  deriving DecidableEq

open Cell
variable {α : Type}

def num [Scalars α] (v : Int) : Cell α := lin (Scalars.constant v)

def add [Scalars α] : Cell α → Cell α → Option (Cell α)
  | .lin a, .lin b => some (.lin (Scalars.add a b))
  | .rc i, .lin b => do return .rc (i+(← Scalars.asInt b))
  | .arr i, .lin b => do return .arr (i+(← Scalars.asInt b))
  | .msg i, .lin b => do return .msg (i+(← Scalars.asInt b))
  | _,_ => none

def sub [Scalars α] : Cell α → Cell α → Option (Cell α)
  | .lin a, .lin b => some (.lin (Scalars.sub a b))
  | .arr 1, .arr 0 => some (num 1)
  | _,_ => none

abbrev Stack (α : Type) := List (Cell α)
structure State (α : Type) where
  fp : Stack α
  bits : List Bool
  stk : Stack α := []
  frames : List (Nat × Stack α) := []
  checks : Stack α := []
  probes : List (Nat × Bool × α) := []
  -- Optional zero-test obligations, separate from the comparison hints.
  -- Each trace must consume every obligation at the stated instruction
  -- and match the exact symbolic operand before branching.
  guards : List (Nat × α × Bool) := []
  direction : Bool := false
  log : Option (Cell α) := none
  error : Option (Cell α) := none
  logged : Bool := false
  allocated : Bool := false

structure Outcome (α : Type) where
  frame : Stack α
  checks : Stack α
  probes : List (Nat × Bool × α)
  log : Option (Cell α)
  error : Option (Cell α)
  deriving DecidableEq

def start (flag : Option Int) (bits : List Bool) : State Form :=
  { fp := (if let some f := flag then [num f] else []) ++
      [lin ⟨0,0,1,0⟩,lin ⟨0,1,0,0⟩,lin ⟨1,0,0,0⟩,rc 0], bits:=bits }

def fp (s : State α) (n : Int) :=
  if n ≤ -3 then s.fp[(-3-n).toNat]? else none

def ap (s : State α) (n : Int) :=
  if n < 0 then s.stk[(-1-n).toNat]? else none

def put (s : State α) (v : Cell α) := {s with stk := v::s.stk}

def part (word scale : Int) := word / scale % 65536 - 32768

def store [Scalars α] (word : Int) (s : State α) : Option (State α) := do
  let d := part word 1
  let a := part word 65536
  let b := part word 4294967296
  if word = instr 18506 0 a b then
    let .factor x ← fp s a | none
    let .factor y ← fp s b | none
    return put s (.lin (← Scalars.product (α:=α) x y))
  else if word = instr 18442 0 (-1) b then return put s (← fp s b)
  else if word = copy b then return put s (← ap s b)
  else if word = instr 18474 0 a b then return put s (← add (← fp s a) (← fp s b))
  else if word = instr 18472 0 a b then return put s (← add (← ap s a) (← fp s b))
  else if word = instr 18472 d 0 b then return put s (← sub (← ap s d) (← fp s b))
  else if word = instr 18473 d 0 b then return put s (← sub (← fp s d) (← fp s b))
  else if word = instr 18482 0 a b then return put s (← add (← fp s a) (← ap s b))
  else if word = instr 18481 d 0 b then return put s (← sub (← fp s d) (← ap s b))
  else if word = instr 18480 0 a b then return put s (← add (← ap s a) (← ap s b))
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
  else if word = instr 16384 d a b then
    -- A join can move the current RC cursor to the AP frame.
    -- Resolve by pointer kind and check the exact absolute offset.
    match ← ap s a with
    | .arr 0 =>
      guard (b=0 ∧ s.logged=true ∧ s.log.isNone=true)
      return {s with log:=some (← ap s d)}
    | .rc base =>
      guard (base+b = (s.checks.length:Int))
      let .lin x ← ap s d | none
      return {s with checks:=.lin x::s.checks}
    | _ => none
  else none

def run [Scalars α] [DecidableEq α] (words : Words) (size logSite payload : Nat) :
    Nat → Nat → State α → Option (Outcome α)
  | 0, _, _ => none
  | fuel+1, pc, s => do
    let w::tail := words.drop pc | none
    let d := part w 1
    let a := part w 65536
    let step := run words size logSite payload fuel
    if w = ret then
      match s.frames with
      | [] =>
        guard (s.guards.isEmpty && s.bits.isEmpty && !s.direction && s.logged==s.log.isSome && s.allocated==s.error.isSome)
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
    else if w = instr 18502 0 a 1 then
      let n::_ := tail | none
      let .lin x ← fp s a | none
      step (pc+2) (put s (.lin (← Scalars.immediate x n)))
    else if w = instr 18470 0 a 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← add (← fp s a) (num n)))
    else if w = instr 18469 d 0 1 then
      let n::_ := tail | none
      step (pc+2) (put s (← sub (← fp s d) (num n)))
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
      let .lin flag ← fp s d | none
      let v ← Scalars.asInt flag
      guard (2≤t ∧ (v=0 ∨ v=1))
      step (pc+(if v=0 then 2 else t.toNat)) s
    else if w = instr 518 d (-1) 1 then
      let t::_ := tail | none
      let .lin operand ← ap s d | none
      guard (2≤t)
      if s.log.isSome then
        guard (d = -1)
        let 1 ← Scalars.asInt operand | none
        step (pc+t.toNat) s
      else
        let (site,value,nonzero)::rest := s.guards | none
        guard (site = pc ∧ value = operand)
        step (pc+(if nonzero then t.toNat else 2)) {s with guards:=rest}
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
#print axioms exactScale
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
