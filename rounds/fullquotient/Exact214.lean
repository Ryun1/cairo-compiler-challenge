import Digits214

namespace DigitImage
open Settle Dynamic.Stake
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123+17*2^64 : Nat)

def absent (n : Nat) : StepResult := ⟨.stop ⟨0,0,1⟩,n⟩
def success (v n : Nat) : StepResult := ⟨.stop ⟨0,v,0⟩,n⟩
def panic : StepResult := ⟨.fail 0 divisionByZero,0⟩

def checked (q base : Nat) :=
  if q<R then success q (base+1) else absent (base+3)

def measured (x y d : Nat) : StepResult :=
  if d=0 then panic else
  if d<K then
    if hi x y<R then checked (x*y/d) 14 else absent 10
  else checked (x*y/d) 15

-- The same canonical limb constraints used by the Billing proof now
-- return Option::None instead of a panic on the nonzero high limb.
theorem overflow (i : Input) (mode : Bool) (z : StepResult) (h l : Nat)
    (used : Nat) (v : Term) (n : Nat) (hv : At i v n) (size : n<R*K) :
    (DigitImage.failure v used).run i mode z h l ↔ R≤n ∧ z=absent (used+3) := by
  unfold At at hv
  unfold DigitImage.failure
  simp only [Node.run,Term.val,hv,Bool.false_eq_true,ite_false]
  constructor
  · rintro ⟨q,r,_,hq,hr,rest⟩
    have zero := Weight.zero_mark q hq
    simp only [zero] at rest
    have good : Dynamic.Stake.split n q r ∧ z=absent (used+3) := by
      by_cases top : q=H
      · rw [ite_eq_left top] at rest
        have nz : q≠0 := by omega
        simp only [nz,ite_false] at rest
        exact ⟨⟨hq,hr,rest.1,by rw [ite_eq_left top]; exact rest.2.1,nz⟩,rest.2.2⟩
      · rw [ite_eq_right top] at rest
        have nz : q≠0 := fun hq => by simpa only [hq,ite_true] using rest.2.2
        simp only [nz,ite_false] at rest
        exact ⟨⟨hq,hr,rest.1,by rw [ite_eq_right top]; exact rest.2.1,nz⟩,rest.2.2⟩
    exact ⟨((split_exact _ _ _ size).mp good.1).1,good.2⟩
  · rintro ⟨big,tag⟩
    have data := (split_exact n (n/R) (n%R) size).mpr ⟨big,rfl,rfl,by omega,by omega⟩
    refine ⟨_,_,fun _ => ⟨rfl,rfl⟩,data.1,data.2.1,data.2.2.1,?_⟩
    have top : n/R≠H := by omega
    simp only [Weight.zero_mark _ data.1,top,data.2.2.2.2,ite_false]
    exact ⟨by simpa only [top,ite_false] using data.2.2.2.1,tag⟩

theorem cast_result (i : Input) (mode : Bool) (z : StepResult) (used : Nat)
    (v : Term) (n : Nat) (hv : At i v n) (size : n<R*K) (next : Node) :
    (DigitImage.cast v used next).run i mode z 0 0 ↔
    if n<R then next.run i mode z 0 0 else z=absent (used+3) := by
  unfold DigitImage.cast
  rw [Node.run,Node.run,overflow _ _ _ _ _ _ _ _ hv size,hv,Term.val]
  simp only [Bool.false_eq_true,ite_false]
  by_cases fit : n<R
  · rw [takeNonzero mode fit (fun h => Nat.not_le_of_lt fit h.1),and_iff_right fit,
      ite_eq_left fit]
  · rw [takeZero mode fit (fun h => fit h.1),and_iff_right (Nat.le_of_not_gt fit),
      ite_eq_right fit]

theorem divided (x y d : Nat) (mode : Bool) (z : StepResult) (used : Nat)
    (pos : 0<d) (hd : d<R) (ha : hi x y<K*R) (hb : lo x y<K)
    (a : At (args x y d) upper (hi x y)) (b : At (args x y d) lower (lo x y))
    (short : d<K → hi x y<R) :
    (DigitImage.divide (plan d) used).run (args x y d) mode z 0 0 ↔
      z=checked (x*y/d) used := by
  obtain ⟨v,w,good,tx,q⟩ := actual x y d pos hd ha hb a b short
  have td : At (args x y d) .total d := fun _ _ => rfl
  unfold DigitImage.divide checked
  rw [Node.run,a,td,Weight.gate_ok _ _ _ v,Node.run,tx,td,Weight.gate_ok _ _ _ w,
      cast_result _ _ _ _ _ _ q good]
  by_cases fit : x*y/d<R
  · rw [ite_eq_left fit,ite_eq_left fit,Node.run,q,Term.val]
    rfl
  · rw [ite_eq_right fit,ite_eq_right fit]

theorem verified (x y d : Nat) (hx : x<R) (hy : y<R) (hd : d<R)
    (mode : Bool) (z : StepResult) :
    expected.run (args x y d) mode z 0 0 ↔ z=measured x y d := by
  obtain ⟨u,v,ha,hb,m,a,b⟩ := digits x y d hx hy
  have td : At (args x y d) .total d := fun _ _ => rfl
  have tx : At (args x y d) .amount x := fun _ _ => rfl
  unfold expected measured
  rw [Node.run,td]
  by_cases zero : d=0
  · rw [ite_eq_left zero,ite_eq_left zero,Node.run,Term.val]
    rfl
  have pos := Nat.pos_of_ne_zero zero
  rw [ite_eq_right zero,ite_eq_right zero,Node.run,tx,Weight.gate_ok _ _ _ u,Node.run,m,
      Weight.gate_ok _ _ _ (by omega : mid x y/K<R),Node.run,Node.run,Node.run]
  simp only [Term.val,ite_true,show (args x y d).row.total=d from rfl,negativeShift _ _ (by decide : K<R),
      Settle.cut d K hd (by decide)]
  by_cases small : d<K
  · have big := (Settle.borrow (by decide : K<R) small).1
    rw [takeNonzero mode big (rejects big),and_iff_right small,ite_eq_left small,
        cast_result _ _ _ _ _ _ a (by omega)]
    by_cases fits : hi x y<R
    · rw [ite_eq_left fits,ite_eq_left fits]
      simpa only [plan,small,ite_true] using
        divided _ _ _ mode z 14 pos hd ha hb a b (fun _ => fits)
    · rw [ite_eq_right fits,ite_eq_right fits]
  · have fit := (fitting hd (Nat.le_of_not_gt small)).2.1
    rw [takeZero mode (Nat.not_le_of_lt fit) (fun h => small h.1),and_iff_right fit,
        ite_eq_right small]
    simpa only [plan,small,ite_false] using
      divided _ _ _ mode z 15 pos hd ha hb a b (fun h => False.elim (small h))

#print axioms verified
end DigitImage
