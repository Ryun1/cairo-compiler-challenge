import Kernel

namespace Slots.Narrow
open Checked Checked.Translation Checked.DivMod
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

-- Decode both possible paths. Each consumes exactly one fresh RC cell,
-- selected by a nonzero test, and both advance AP by exactly two cells.
structure Code where
  failure : Insn
  failed : Check
  success : Insn
  succeeded : Check
  skip : Nat
  deriving DecidableEq

def control (w flags : Nat) (dst : Int) : Bool :=
  decide (w / 2^48 = flags ∧ offset w = dst ∧
          offset (w/2^16) = -1 ∧ offset (w/2^32) = 1)

def rc (w : Nat) : Option Check := do
  let flags := w / 2^48
  let fp := flags.testBit 1
  guard (flags = 16384 + 2*fp.toNat)
  return ⟨ap (offset w),⟨fp,offset (w/2^16)⟩,offset (w/2^32)⟩

def decodeCast (pc : Nat) : List Nat → Option Code
  | [a,b,c,d,e,f,g,h,i,j] => do
    guard (control a (2048+512+4+2) 0)
    guard (b=7)
    guard (control f (256+4+2+1) (-1))
    guard (5+g>10)
    return ⟨← decode [c,d],← rc e,← decode [h,i],← rc j,pc+5+g⟩
  | _ => none

def shape (ptr : Ref) (i : Int) (dest : Nat) : Code :=
  let read := Check.mk (ap (-1)) (ptr.move 2) i
  ⟨⟨ap (-5),ap 0,.imm K,false,true⟩,read,
   ⟨ap 0,ap (-5),.imm (R-K),false,true⟩,read,dest⟩

def Code.holds (c : Code) (m : Mem) : Prop :=
  if m (ap 0) = 0 then c.failure.holds m 1 ∧ c.failed.dst.read m 2 < R
  else c.success.holds m 1 ∧ c.succeeded.dst.read m 2 < R

def Code.access (c : Code) (m : Mem) :=
  let slot := if m (ap 0) = 0 then c.failed else c.succeeded
  (slot.base.read m 2,slot.index,slot.dst.read m 2)

def Certified (pc dest : Nat) (ptr : Ref) (i : Int) (words : List Nat) : Prop :=
  ∃ c, decodeCast pc words = some c ∧ c.skip = dest ∧
    ∀ m : Mem,
      let high := m (ap (-4))
      let mark := m (ap 1)
      high < R →
      c.access m = (ptr.read m 0,i,mark) ∧
      (c.holds m ↔
        if m (ap 0) = 0 then K ≤ high ∧ mark = high-K
        else high < K ∧ mark = high+(R-K))

theorem certify (pc dest : Nat) (ptr : Ref) (i : Int) (words : List Nat)
    (ok : decodeCast pc words = some (shape ptr i dest)) :
    Certified pc dest ptr i words := by
  refine ⟨_,ok,rfl,?_⟩
  intro m high mark bound
  constructor
  · simp only [Code.access,shape,ite_self,Ref.stable]
    rfl
  · by_cases zero : m (ap 0) = 0
    · simp only [Code.holds,ite_eq_left zero]
      change (high = (mark+K)%P ∧ mark<R) ↔ _
      constructor
      · rintro ⟨h,lt⟩
        rw [Nat.mod_eq_of_lt (by omega)] at h
        omega
      · rintro ⟨_,eq⟩
        rw [Nat.mod_eq_of_lt (by omega)]
        omega
    · simp only [Code.holds,ite_eq_right zero]
      change (mark = (high+(R-K))%P ∧ mark<R) ↔ _
      rw [Nat.mod_eq_of_lt (by omega)]
      omega

#print axioms certify
end Slots.Narrow
