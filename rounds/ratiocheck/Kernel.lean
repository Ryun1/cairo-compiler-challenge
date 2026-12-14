import Domain
import Slots

namespace Slots.Kernel
open Checked Checked.Translation Checked.DivMod

structure Window where
  ptr : Ref
  index : Int
  input : Ref
  d : Nat
  pc : Nat
  hint : Hint
  words : List Nat

def prior (v : Ref) := v.fp = true ∨ v.off < 0

def Window.valid (s : Window) : Bool :=
  decide ((s.ptr.fp = true ∨ s.ptr.off < 0) ∧
          (s.input.fp = true ∨ s.input.off < 0) ∧
          s.ptr ≠ s.input ∧ 0 ≤ s.index ∧
          0 < s.d ∧ s.d < 2^122 ∧
          s.hint = ⟨s.pc,s.input,s.d,ap 0,ap 1⟩ ∧
          parse s.words = some (template s.input s.ptr s.index s.d))

def scratch (m : Mem) : Cells :=
  ⟨m (ap 0), m (ap 1), m (ap 2), m (ap 3)⟩

def addresses (c : Code) (m : Mem) :=
  ((c.rem.base.read m 0,c.rem.index),
   (c.shifted.base.read m 2,c.shifted.index),
   (c.quotient.base.read m 3,c.quotient.index))

def checks (c : Code) (m : Mem) :=
  (c.rem.dst.read m 0,c.shifted.dst.read m 2,c.quotient.dst.read m 3)

def install (m : Mem) (s : Cells) : Mem := fun a =>
  if a.fp || decide (a.off < 0) then m a
  else match a.off.toNat with
    | 0 => s.q
    | 1 => s.r
    | 2 => s.shift
    | 3 => s.prod
    | _ => m a

theorem preserve (m : Mem) (s : Cells) (v : Ref) (h : prior v) :
    v.read (install m s) 0 = v.read m 0 := by
  rcases v with ⟨_|_,off⟩ <;> simp [prior] at h <;> simp [Ref.read,install, *]

theorem recover (m : Mem) (s : Cells) :
    scratch (install m s) = s := by rfl

theorem exactCells (n ptr : Ref) (idx : Int) (d : Nat) (pos : 0 < d)
    (small : d < 2^122) (m : Mem) :
    (template n ptr idx d).holds m ↔
      scratch m = normal (n.read m 0) d ∧ n.read m 0 / d < W := by
  rw [interpret,← division _ _ _ pos small]
  unfold constraints raw scratch
  rw [Nat.mul_comm (m (ap 0)) d]
  rfl

-- Incoming AP and FP bases must be disjoint from the fresh slots, as in
-- the typed VM stack discipline. Each double dereference addresses the
-- next cell of the range-check segment, whose witness is projected out.
def Certified (s : Window) : Prop :=
  ∃ c, parse s.words = some c ∧
    ∀ (m : Mem),
      let p := s.ptr.read m 0
      let n := s.input.read m 0
      let i := s.index
      addresses c m = ((p,i),(p,i+1),(p,i+2)) ∧
      checks c m = ((scratch m).r,(scratch m).shift,(scratch m).q) ∧
      (c.holds m ↔ scratch m = normal n s.d ∧ n / s.d < W) ∧
      (n / s.d < W →
        let extended := install m (normal n s.d)
        c.holds extended ∧ s.input.read extended 0 = n ∧
        s.ptr.read extended 0 = p ∧
        (ap (-4)).read extended 4 = n/s.d ∧
        (ap (-3)).read extended 4 = n%s.d)

theorem certify (s : Window) (ok : s.valid) : Certified s := by
  simp only [Window.valid,decide_eq_true_eq] at ok
  obtain ⟨ptr,n,_,_,pos,small,_,parsed⟩ := ok
  refine ⟨_,parsed,?_⟩
  intro m
  refine ⟨?_,rfl,exactCells _ _ _ _ pos small _,?_⟩
  · simp only [addresses,template,Ref.stable]
  · intro fits
    refine ⟨?_,preserve _ _ _ n,preserve _ _ _ ptr,rfl,rfl⟩
    rw [exactCells _ _ _ _ pos small, preserve _ _ _ n, recover]
    exact ⟨rfl,fits⟩

#print axioms certify
end Slots.Kernel
