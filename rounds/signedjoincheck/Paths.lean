namespace Checked.Join
open Checked.Signed

inductive Term where
  | arg (n : Nat)
  | imm (v : Int)
  | add (x y : Term)
  | sub (x y : Term)
  deriving DecidableEq

def math (f : Nat → Int) : Term → Int
  | .arg i => f i
  | .imm v => v
  | .add x y => math f x + math f y
  | .sub x y => math f x - math f y

def field (f : Nat → Int) : Term → Int
  | .arg i => enc (f i)
  | .imm v => enc v
  | .add x y => enc (field f x + field f y)
  | .sub x y => enc (field f x - field f y)

theorem value (f : Nat → Int) (t : Term) : field f t = enc (math f t) := by
  induction t with
  | arg | imm => rfl
  | add x y hx hy => simp only [field,math,hx,hy,forward]
  | sub x y hx hy =>
    simp only [field,math,hx,hy]
    exact (Int.sub_emod _ _ _).symm

theorem solve (f : Nat → Int) (x y : Term) (v : Int) :
    (0 ≤ v ∧ v < P ∧ field f x = enc (v + field f y)) ↔ v = field f (.sub x y) := by
  rw [value,value,value,math,backward]

-- Stack grows towards the list head. The two saved frame cells are
-- excluded from FP reads, as are offsets beyond actual input arguments.
abbrev Stack := List Term

def fp (args : Stack) (i : Int) : Option Term :=
  if i ≤ -3 then args[(-3-i).toNat]? else none

def ap (stack : Stack) (i : Int) : Option Term :=
  if i < 0 then stack[(-1-i).toNat]? else none

def component (word scale : Int) := word / scale % 65536 - 32768

-- Decode only fresh AP writes. Reverse addition solves for the fresh
-- summand and is represented by Term.sub, justified by solve.
def store (word : Int) (args stk : Stack) : Option Term := do
  let d := component word 1
  let a := component word 65536
  let b := component word 4294967296
  if word = instr 18442 0 (-1) b then fp args b
  else if word = instr 18450 0 (-1) b then ap stk b
  else if word = instr 18474 0 a b then return .add (← fp args a) (← fp args b)
  else if word = instr 18472 0 a b then return .add (← ap stk a) (← fp args b)
  else if word = instr 18482 0 a b then return .add (← fp args a) (← ap stk b)
  else if word = instr 18480 0 a b then return .add (← ap stk a) (← ap stk b)
  else if word = instr 18473 d 0 b then return .sub (← fp args d) (← fp args b)
  else if word = instr 18472 d 0 b then return .sub (← ap stk d) (← fp args b)
  else if word = instr 18481 d 0 b then return .sub (← fp args d) (← ap stk b)
  else if word = instr 18480 d 0 b then return .sub (← ap stk d) (← ap stk b)
  else none

-- The mixed functions leave a checked suffix. It is the previous
-- signed template with one extra parameter between FP and the RC cell.
def shiftRC (w : Int) : Int :=
  if w = instr 16386 (-1) (-6) 0 then instr 16386 (-1) (-7) 0
  else if w = instr 16386 (-1) (-6) 1 then instr 16386 (-1) (-7) 1
  else if w = instr 18470 0 (-6) 1 then instr 18470 0 (-7) 1
  else w

def suffix (width : Nat) (pair : Bool) : Words :=
  ((escapes width pair).drop 2).map shiftRC

inductive Exit where
  | direct (tag x y : Term)
  | checked (width : Nat) (pair : Bool) (prior result : Term)
  deriving DecidableEq

def Fits (h : Int) (f : Nat → Int) (t : Term) : Prop :=
  -h ≤ math f t ∧ math f t < h

def Typed (h : Int) (f : Nat → Int) : Term → Prop
  | .arg i => Fits h f (.arg i)
  | .imm v => Fits h f (.imm v)
  | .add a b => Fits h f (.add a b) ∧ Typed h f a ∧ Typed h f b
  | .sub a b => Fits h f (.sub a b) ∧ Typed h f a ∧ Typed h f b

-- Only the final checked result may leave the destination range.
-- Its two operands stay typed and its result fits the wider interval
-- required by the three-path signed RC proof.
def Safe (h : Int) (f : Nat → Int) : Exit → Prop
  | .direct (.imm 0) x y => Typed h f x ∧ Typed h f y
  | .checked _ _ x (.add a b) =>
    Typed h f x ∧ Typed h f a ∧ Typed h f b ∧ Fits (2*h) f (.add a b)
  | .checked _ _ x (.sub a b) =>
    Typed h f x ∧ Typed h f a ∧ Typed h f b ∧ Fits (2*h) f (.sub a b)
  | _ => False

-- Branches use only exact boolean arguments. Recursion consumes a
-- separate instruction budget and every successful path ends in a full
-- return or at the beginning of a validated checked suffix.
def run (args : Stack) (width : Nat) (pair : Bool) :
    Nat → Words → Stack → Option Exit
  | 0, _, _ => none
  | _+1, [], _ => none
  | k+1, word::rest, stk => do
    if word = ret then
      guard rest.isEmpty
      let y::x::tag::_ := stk | none
      return .direct tag x y
    else if word = instr 2566 0 (-1) 1 then
      guard ((word::rest) == suffix width pair)
      let y::x::_ := stk | none
      return .checked width pair x y
    else if word = lit then
      let i::tail := rest | none
      run args width pair k tail (.imm i :: stk)
    else if word = instr 263 (-1) (-1) 1 then
      let delta::tail := rest | none
      guard (delta ≥ 2)
      run args width pair k (tail.drop (delta-2).toNat) stk
    else if word = instr 519 (component word 1) (-1) 1 then
      let delta::tail := rest | none
      guard (delta ≥ 2)
      let .imm n ← fp args (component word 1) | none
      guard (n = 0 ∨ n = 1)
      let next := if n = 0 then tail else tail.drop (delta-2).toNat
      run args width pair k next stk
    else
      run args width pair k rest ((← store word args stk)::stk)

#print axioms value
#print axioms solve
end Checked.Join
