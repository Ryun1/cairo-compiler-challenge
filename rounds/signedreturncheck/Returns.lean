namespace Ret
open Checked.Signed
set_option maxRecDepth 8192
set_option maxHeartbeats 2400000

-- Ordinary data stay symbolic. A control value is only used for equality
-- tests against 0, 1 or 2. The annual selector's last class covers 3..255.
inductive Cell where
  | arg (i : Nat)
  | litVal (n : Int)
  | control (n : Int)
  | mul (x y : Cell)
  | ptr (offset : Int)
  | hole
  deriving DecidableEq
open Cell

abbrev Stack := List Cell
abbrev End := Stack × Option Cell × Bool

structure State where
  fp : Stack
  stk : Stack := []
  frames : List (Nat × Stack) := []
  log : Option Cell := none
  read : Bool := false

def fp (s : State) (n : Int) :=
  if n ≤ -3 then s.fp[(-3-n).toNat]? else none

def ap (s : State) (n : Int) :=
  if n < 0 then s.stk[(-1-n).toNat]? else none

def put (s : State) (v : Cell) := {s with stk := v::s.stk}

def component (word scale : Int) := word / scale % 65536 - 32768

def store (word : Int) (s : State) : Option State := do
  let d := component word 1
  let a := component word 65536
  let b := component word 4294967296
  if word = instr 18442 0 (-1) b then return put s (← fp s b)
  else if word = copy b then return put s (← ap s b)
  else if word = instr 18512 0 a b then return put s (.mul (← ap s a) (← ap s b))
  else if word = instr 18504 0 a b then return put s (.mul (← ap s a) (← fp s b))
  else if word = instr 16387 d a 0 then
    let .ptr 0 ← fp s a | none
    guard (s.log.isNone && !s.read)
    return {s with log := some (← fp s d)}
  else if word = instr 18432 0 a 0 then
    let .ptr 0 ← ap s a | none
    guard (!s.read)
    return put {s with read := true} (← s.log)
  else if word = instr 18480 d 0 b then
    let .ptr e ← ap s d | none
    let .ptr t ← ap s b | none
    guard (e=1 ∧ t=0)
    return put s (.litVal (e-t))
  else none

-- Saved PC and FP are modeled by frames, with their two physical cells
-- reserved on the AP stack. Only fresh writes and negative reads are decoded.
def run (words : Words) (size : Nat) (alloc : Bool) :
    Nat → Nat → State → Option End
  | 0, _, _ => none
  | fuel+1, pc, s => do
    let w::tail := words.drop pc | none
    let d := component w 1
    if w = ret then
      match s.frames with
      | [] => return ((s.stk.take size).reverse,s.log,s.read)
      | (back,saved)::rest =>
        run words size alloc fuel back {s with fp:=saved,frames:=rest}
    else if w = instr 4356 0 1 1 then
      let delta::_ := tail | none
      guard (2≤delta)
      let next := {s with fp:=s.stk.take 4,stk:=.hole::.hole::s.stk, frames:=(pc+2,s.fp)::s.frames}
      run words size alloc fuel (pc+delta.toNat) next
    else if w = lit then
      let n::_ := tail | none
      run words size alloc fuel (pc+2) (put s (.litVal n))
    else if w = instr 1031 (-1) (-1) 1 then
      let n::_ := tail | none
      guard (0<n ∧ n≤8)
      if pc=0 ∧ alloc then
        guard (n=1)
        run words size alloc fuel (pc+2) (put s (.ptr 0))
      else
        run words size alloc fuel (pc+2) {s with stk:=List.replicate n.toNat .hole ++ s.stk}
    else if w = instr 18469 d 0 1 then
      let n::_ := tail | none
      let .control v ← fp s d | none
      guard (n=1 ∨ n=2)
      run words size alloc fuel (pc+2) (put s (.control (v-n)))
    else if w = instr 18470 0 (-3) 1 then
      let 1::_ := tail | none
      let .ptr 0 ← fp s (-3) | none
      run words size alloc fuel (pc+2) (put s (.ptr 1))
    else if w = instr 263 (-1) (-1) 1 then
      let delta::_ := tail | none
      guard (2≤delta)
      run words size alloc fuel (pc+delta.toNat) s
    else if w = instr 519 d (-1) 1 then
      let delta::_ := tail | none
      guard (2≤delta)
      let .control v ← fp s d | none
      run words size alloc fuel (pc+(if v=0 then 2 else delta.toNat)) s
    else if w = instr 518 (-1) (-1) 1 then
      let delta::_ := tail | none
      guard (2≤delta)
      let cond ← ap s (-1)
      let v ← match cond with
        | .control n => some n
        | .litVal 1 => some 1
        | _ => none
      run words size alloc fuel (pc+(if v=0 then 2 else delta.toNat)) s
    else run words size alloc fuel (pc+1) (← store w s)

def weight (words : Words) (p q : Int) :=
  run words 4 false 40 0 {fp := [control q,control p,arg 1,arg 0]}

def logged (words : Words) (p : Int) :=
  run words 5 true 40 0 {fp := [arg 1,control p,arg 0]}

def quote (words : Words) (c : Int) :=
  run words 3 false 40 0 {fp := [arg 2,control c,arg 1,arg 0]}

def selection (p : Int) := if p=0 then litVal (-7) else arg 0
def conditional (p q : Int) :=
  if q=0 then litVal 12 else if p=0 then arg 1 else arg 0
def observed (p : Int) := if p=0 then litVal (-10) else arg 0
def annual (c : Int) :=
  if c=0 then arg 0 else if c=1 then arg 1 else if c=2 then litVal (-1000) else litVal 1000

def pair (a b : Cell) : End := ([litVal 0,a,b,mul a b],none,false)
def withLog (a : Cell) : End :=
  ([litVal 0,a,mul a (arg 1),arg 0,litVal 1],some (arg 0),true)
def rate (a : Cell) : End := ([litVal 0,a,mul a (arg 2)],none,false)

theorem selector (band k : Int) (h : 0≤band ∧ band<256) (test : 0≤k ∧ k≤2) :
    (enc (band-k) = 0 ↔ min band 3 = k) ∧ annual (min band 3) = annual band := by
  have bound : 256 < W := by decide
  have large : 256 < P := by decide
  rw [small (band-k) (by omega)]
  constructor
  · split <;> omega
  · unfold annual
    by_cases h₁ : band≤3
    · rw [show min band 3 = band by omega]
    · rw [show min band 3 = 3 by omega]
      simp [show band≠0 by omega,show band≠1 by omega,show band≠2 by omega]

def value (f : Nat → Int) : Cell → Int
  | .arg i => f i
  | .litVal n | .control n => n
  | .mul x y => value f x * value f y
  | .ptr n => n
  | .hole => 0

def inside (n x : Int) := -n≤x ∧ x<n

theorem branches (f : Nat → Int) (n p q : Int) (scale : 12<n)
    (a : inside n (f 0)) (b : inside n (f 1)) :
    inside n (value f (selection p)) ∧ inside n (value f (conditional p q)) ∧
    inside n (value f (observed p)) := by
  unfold selection conditional observed
  split <;> split <;> simp only [inside,value] at * <;> omega

theorem annualRange (f : Nat → Int) (c : Int)
    (a : inside (2^15) (f 0)) (b : inside (2^31) (f 1)) :
    inside (2^31) (value f (annual c)) := by
  unfold annual
  repeat
    first | (simp only [inside,value] at *; omega) | split

theorem product (x y n h : Int) (a : inside n x) (b : inside n y)
    (scale : n*n<h) :
    inside h (x*y) ∧ enc (enc x*enc y)=enc (x*y) := by
  have npos : 0≤n := by unfold inside at *; omega
  have cert : Signed.rectangle ⟨-n,n⟩ ⟨-n,n⟩ ⟨-(n*n),n*n⟩ := by
    have := Int.mul_nonneg npos npos
    simp only [Signed.rectangle,Signed.inside,Int.neg_mul,Int.mul_neg,Int.neg_neg]
    omega
  have bound := Signed.corners x y _ _ _
    ⟨a.1,Int.le_of_lt a.2⟩ ⟨b.1,Int.le_of_lt b.2⟩ cert
  simp only [Signed.inside] at bound
  exact ⟨by unfold inside; omega,(Int.mul_emod _ _ _).symm⟩

#print axioms selector
#print axioms branches
#print axioms annualRange
#print axioms product
end Ret
