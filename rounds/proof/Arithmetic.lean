import Std

namespace Checked

inductive Op where | add | sub

structure Bounds where
  lo : Nat
  hi : Nat

def inRange (x : Nat) (a : Bounds) := a.lo ≤ x ∧ x ≤ a.hi

def prime : Nat := 2^251 + 17 * 2^192 + 1

-- Partial unsigned checked arithmetic. none denotes the original failure arm.
def source (op : Op) (limit x y : Nat) : Option Nat :=
  match op with
  | .add => if x + y ≤ limit then some (x+y) else none
  | .sub => if y ≤ x then some (x-y) else none

-- The checked endpoint equations from proof/arithmetic.rs. Rust's checked
-- operations additionally reject machine overflow and negative endpoints.
def valid (op : Op) (a b out : Bounds) (limit : Nat) : Prop :=
  a.hi ≤ limit ∧ b.hi ≤ limit ∧ out.lo ≤ out.hi ∧ out.hi ≤ limit ∧
  match op with
  | .add => a.lo ≤ out.lo ∧ a.hi ≤ out.hi ∧
      out.lo - a.lo = b.lo ∧ out.hi - a.hi = b.hi
  | .sub => out.lo + b.hi = a.lo ∧ out.hi + b.lo = a.hi

-- The subtraction constraint is relational. No assumption that the VM
-- supplied the correct field witness for the output cell.
def accepts (op : Op) (x y z : Nat) : Prop :=
  z < prime ∧ match op with
    | .add => z = (x + y) % prime
    | .sub => x = (z + y) % prime

theorem sound_complete (op : Op) (a b out : Bounds) (limit x y z : Nat)
    (h : valid op a b out limit) (hx : inRange x a) (hy : inRange y b)
    (small : limit < 2^128) :
    accepts op x y z ↔ source op limit x y = some z ∧ inRange z out := by
  have hp : 2^129 < prime := by decide
  unfold inRange at *
  obtain ⟨ha,hb,_,ho,edges⟩ := h
  cases op with
  | add =>
    simp only [accepts, source, Nat.mod_eq_of_lt (show x+y < prime by omega)]
    simp only at edges
    rw [ite_eq_left (show x+y ≤ limit by omega)]
    simp only [Option.some.injEq]
    omega
  | sub =>
    simp only at edges
    have le : y ≤ x := by omega
    simp only [accepts, source, ite_eq_left le, Option.some.injEq]
    constructor
    · rintro ⟨hz, e⟩
      by_cases hv : z+y < prime
      · rw [Nat.mod_eq_of_lt hv] at e
        omega
      · rw [Nat.mod_eq_sub_mod (by omega : prime ≤ z+y),
            Nat.mod_eq_of_lt (by omega : z+y-prime < prime)] at e
        omega
    · intro h
      rw [Nat.mod_eq_of_lt (by omega : z+y < prime)]
      omega

theorem total (op : Op) (a b out : Bounds) (limit x y : Nat)
    (h : valid op a b out limit) (hx : inRange x a) (hy : inRange y b)
    (small : limit < 2^128) : ∃ z, accepts op x y z := by
  have hp : 2^129 < prime := by decide
  unfold inRange at hx hy
  obtain ⟨ha,hb,_,ho,edges⟩ := h
  cases op with
  | add => exact ⟨x+y, by omega, (Nat.mod_eq_of_lt (by omega : x+y < prime)).symm⟩
  | sub =>
    simp only at edges
    exact ⟨x-y, by simp only [accepts, Nat.mod_eq_of_lt (by omega : x-y+y < prime)]; omega⟩

#print axioms sound_complete
#print axioms total
end Checked

namespace Checked

-- Straight-line CASM fragment. Frame arguments and stack cells are supplied
-- newest first. Invalid reads, unexpected control flow and missing ret fail.
inductive Arg
  | fp (i : Nat)
  | ap (i : Nat)
  | imm (v : Nat)

def Arg.read (args stack : List Nat) : Arg → Option Nat
  | .fp i => args[i]?
  | .ap i => stack[i]?
  | .imm v => some v

def Arg.render : Arg → String
  | .fp i => "[fp + -" ++ toString (i+3) ++ "]"
  | .ap i => "[ap + -" ++ toString (i+1) ++ "]"
  | .imm v => toString v

inductive Instr
  | copy (x : Arg)
  | add (x y : Arg)
  | sub (x y : Arg)
  | ret

def Instr.render : Instr → String
  | .copy x => "[ap + 0] = " ++ x.render ++ ", ap++;"
  | .add x y => "[ap + 0] = " ++ x.render ++ " + " ++ y.render ++ ", ap++;"
  | .sub x y => x.render ++ " = [ap + 0] + " ++ y.render ++ ", ap++;"
  | .ret => "ret;"

def run (args stack : List Nat) : List Instr → Option (List Nat)
  | [] => none
  | [.ret] => some (stack.take 3)
  | .ret :: _ :: _ => none
  | .copy x :: rest => do
    run args ((← x.read args stack) :: stack) rest
  | .add x y :: rest => do
    let v := ((← x.read args stack) + (← y.read args stack)) % prime
    run args (v :: stack) rest
  | .sub x y :: rest => do
    let v := ((← x.read args stack) + prime - (← y.read args stack)) % prime
    run args (v :: stack) rest

theorem sub_semantics (x y z : Nat) (hx : x < prime) (hy : y < prime) :
    accepts .sub x y z ↔ z = (x + prime - y) % prime := by
  simp only [accepts]
  by_cases h : y ≤ x
  · rw [Nat.mod_eq_sub_mod (by omega : prime ≤ x+prime-y),
        Nat.mod_eq_of_lt (by omega : x+prime-y-prime < prime)]
    constructor
    · rintro ⟨hz,e⟩
      by_cases h' : z+y < prime
      · rw [Nat.mod_eq_of_lt h'] at e
        omega
      · rw [Nat.mod_eq_sub_mod (by omega : prime ≤ z+y),
            Nat.mod_eq_of_lt (by omega : z+y-prime < prime)] at e
        omega
    · intro e
      rw [Nat.mod_eq_of_lt (by omega : z+y < prime)]
      omega
  · rw [Nat.mod_eq_of_lt (by omega : x+prime-y < prime)]
    constructor
    · rintro ⟨hz,e⟩
      by_cases h' : z+y < prime
      · rw [Nat.mod_eq_of_lt h'] at e
        omega
      · rw [Nat.mod_eq_sub_mod (by omega : prime ≤ z+y),
            Nat.mod_eq_of_lt (by omega : z+y-prime < prime)] at e
        omega
    · intro e
      rw [Nat.mod_eq_sub_mod (by omega : prime ≤ z+y),
          Nat.mod_eq_of_lt (by omega : z+y-prime < prime)]
      omega

theorem reduceAdd {x y : Nat} (h : x+y < prime) : (x+y)%prime = x+y :=
  Nat.mod_eq_of_lt h

theorem reduceSub {x y : Nat} (h : y ≤ x) (k : x < prime) :
    (x + prime - y) % prime = x-y := by
  rw [Nat.mod_eq_sub_mod (by omega : prime ≤ x+prime-y),
      Nat.mod_eq_of_lt (by omega : x+prime-y-prime < prime)]
  omega

#print axioms sub_semantics
end Checked
