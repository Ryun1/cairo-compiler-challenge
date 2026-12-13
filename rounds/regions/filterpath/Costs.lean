import Std

namespace Traversal

structure Cost where
  steps : Nat
  holes : Nat
  checks : Nat
  deriving DecidableEq, Repr

def plus (l r : Cost) : Cost :=
  ⟨l.steps+r.steps,l.holes+r.holes,l.checks+r.checks⟩

-- Inspect signed CASM words from the entry of the admitted loop to
-- the recursive transfer. Accept only the instruction modes in the
-- reviewed templates. There are no array-allocation hints inside the
-- body. The only bare AP advances here are unfilled alignment slots.
def walk (words : List Int) (entry rc : Nat) :
    Nat → Nat → List Bool → Cost → Option Cost
  | 0, _, _, _ => none
  | fuel+1, pc, decisions, cost => do
    let w ← words[pc]?
    let arg ← words[pc+1]?
    let f := w.toNat / 2^48
    let x := w.toNat / 2^16 % 2^16
    let next := { cost with steps := cost.steps + 1 }
    if f=0x1104 then
      let ret ← words[pc+2]?
      if decisions=[] ∧ pc+arg=(entry:Int) ∧ ret.toNat / 2^48=0x208b then
        some next
      else none
    else if f=0x206 ∨ f=0xa06 then
      let b::bs := decisions | none
      walk words entry rc fuel (pc+if b then arg.toNat else 2) bs next
    else if f=0x107 then
      walk words entry rc fuel (pc+arg.toNat) decisions next
    else if f=0x407 then
      walk words entry rc fuel (pc+2) decisions
        { next with holes := cost.holes+arg.toNat }
    else if f=0x4002 ∧ x=rc then
      walk words entry rc fuel (pc+1) decisions { next with checks := cost.checks+1 }
    else if f ∈ [0x4002,0x4003,0x4802,0x480a,0x4812,0x4828,0x4829] then
      walk words entry rc fuel (pc+1) decisions next
    else if f ∈ [0x4824,0x4825,0x4826,0x4846] then
      walk words entry rc fuel (pc+2) decisions next
    else none

-- Decisions correspond to admitted withdrawal, present head,
-- comparison direction, successful tick. Neither gas exhaustion nor
-- an early panic is charged as a complete iteration.
def path (words : List Int) (entry rc : Nat) (first : Bool) :=
  walk words entry rc 40 entry [true,true,first,true] ⟨0,0,0⟩

def total (cost : Bool → Cost) : List Bool → Cost
  | [] => ⟨0,0,0⟩
  | b::bs => plus (cost b) (total cost bs)

theorem every (before after : Bool → Cost)
    (h : ∀ b, (after b).steps+2 ≤ (before b).steps ∧
              (after b).holes = 0 ∧ (after b).checks = (before b).checks)
    (xs : List Bool) :
    (total after xs).steps+2*xs.length ≤ (total before xs).steps ∧
    (total after xs).holes = 0 ∧
    (total after xs).checks = (total before xs).checks := by
  induction xs with
  | nil => simp [total]
  | cons b bs ih =>
    have := h b
    simp only [total,plus,List.length_cons]
    omega

#print axioms Traversal.every
end Traversal
