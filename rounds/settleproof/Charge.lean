import Debit
import Math

namespace Settle
open Dynamic.Stake
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123 + 17*2^64 : Nat)
local notation "M" => (2^32-1 : Nat)

theorem overflow (i : Input) (mode : Bool) (z : StepResult) (h l : Nat)
    (t : Term) (g : Nat) (ht : At i t g) (v : Term) (n : Nat) (hv : At i v n) (size : n<R*K) :
    (wideFailure t v).run i mode z h l ↔ R≤n ∧ z=⟨.fail g chargeOverflow,11⟩ := by
  unfold At at ht hv
  unfold wideFailure
  simp only [Node.run,Term.val,hv,ht]
  constructor
  · rintro ⟨q,r,_,hq,hr,rest⟩
    have zero := Weight.zero_mark q hq
    simp only [zero] at rest
    have good : Dynamic.Stake.split n q r ∧ z=⟨.fail g chargeOverflow,11⟩ := by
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

theorem low (i : Input) (mode : Bool) (z : StepResult)
    (t : Term) (g : Nat) (ht : At i t g) (hg : g<K) (safe : i.account.valid)
    (typed : i.row.valid) (pos : 0<i.row.total) (small : i.row.total<K) :
    (lowCharge t).run i mode z 0 0 ↔ z=invoice i.account i.row g := by
  obtain ⟨hx,hw,_,rate⟩ := typed
  have size : i.row.amount*i.row.units<R*K := numerator _ _ hx (by omega)
  have fit : (i.row.amount*i.row.units/i.row.total)<R*K := Nat.lt_of_le_of_lt (Nat.div_le_self _ _) size
  have := Nat.mod_lt i.row.amount pos
  have m := Nat.mul_le_mul (show i.row.amount%i.row.total≤K-1 by omega) hw
  have smallRem : i.row.amount%i.row.total*i.row.units<R := by omega
  let extra := Term.mul (.rem .amount .total) .units
  have he : At i extra (i.row.amount%i.row.total*i.row.units) := by
    intro j k
    unfold extra
    rw [Term.val,Term.val,Term.val,Term.val,Term.val]
    exact Nat.mod_eq_of_lt (by omega)
  let v := Term.add (.mul (.div .amount .total) .units) (.div extra .total)
  have hv : At i v (i.row.amount*i.row.units/i.row.total) := by
    intro j k
    unfold v
    rw [Term.val,Term.val,Term.val,Term.val,Term.val,Term.val,Term.val,he,Term.val,
        Nat.mod_add_mod,factor _ _ _ pos]
    exact Nat.mod_eq_of_lt (by omega)
  unfold lowCharge invoice
  rw [Node.run,Term.val,Term.val,Weight.gate_ok _ _ _ (Weight.small_plan i.row.total i.row.amount pos small hx),
      Node.run,he,Term.val,Weight.gate_ok _ _ _ (Weight.small_plan i.row.total _ pos small smallRem),
      Node.run,Node.run,overflow _ _ _ _ _ _ _ ht _ _ hv fit,hv,Term.val,
      ite_eq_right (Nat.ne_of_gt pos)]
  simp only [Bool.false_eq_true,ite_false]
  by_cases valid : (i.row.amount*i.row.units/i.row.total)<R
  · rw [takeNonzero mode valid (fun h => Nat.not_le_of_lt valid h.1),
        and_iff_right valid,ite_eq_left valid,ite_eq_left small,ite_eq_left small]
    exact rebate_correct _ _ _ _ _ _ _ _ _ _ ht hv safe hg valid rate
  · rw [takeZero mode valid (fun h => valid h.1),and_iff_right (Nat.le_of_not_gt valid),
        ite_eq_right valid]

theorem high (i : Input) (mode : Bool) (z : StepResult)
    (t : Term) (g : Nat) (ht : At i t g) (hg : g+940<K) (safe : i.account.valid)
    (typed : i.row.valid) (large : K≤i.row.total) :
    (highCharge t).run i mode z 0 0 ↔ z=invoice i.account i.row g := by
  obtain ⟨hx,hw,hd,rate⟩ := typed
  have pos : 0<i.row.total := by omega
  have size : i.row.amount*i.row.units<R*K := numerator _ _ hx (by omega)
  have fit : i.row.amount*i.row.units/i.row.total<R := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have cover : i.row.amount*i.row.units/i.row.total<chargeCap := by
    have num := Nat.mul_le_mul (show i.row.amount≤R-1 by omega) hw
    exact Nat.lt_succ_of_le (Nat.le_trans (Nat.div_le_div_left large (by omega))
        (Nat.div_le_div_right num))
  have good : Weight.Valid (.quotient chargeCap) (i.row.amount*i.row.units) i.row.total :=
    ⟨pos,by omega,show chargeCap*R<P by decide +kernel,cover,fit⟩
  have hp : At i (.mul .amount .units) (i.row.amount*i.row.units) := by
    intro a b
    rw [Term.val,Term.val,Term.val]
    exact Nat.mod_eq_of_lt (by omega)
  have hv : At i (.div (.mul .amount .units) .total) (i.row.amount*i.row.units/i.row.total) := by
    intro a b
    rw [Term.val,hp,Term.val]
  have tg : At i (.add t (.num 940)) (g+940) := by
    intro a b
    rw [Term.val,ht,Term.val,Nat.mod_eq_of_lt (by omega)]
  unfold highCharge invoice
  rw [Node.run,hp,Term.val,Weight.gate_ok _ _ _ good,ite_eq_right (Nat.ne_of_gt pos),
      ite_eq_left fit,ite_eq_right (Nat.not_lt_of_le large),ite_eq_right (Nat.not_lt_of_le large)]
  exact rebate_correct _ _ _ _ _ _ _ _ _ _ tg hv safe hg fit rate

theorem charge_correct (i : Input) (mode : Bool) (z : StepResult)
    (t : Term) (g : Nat) (ht : At i t g) (hg : g+940<K) (safe : i.account.valid)
    (typed : i.row.valid) :
    (charge t).run i mode z 0 0 ↔ z=invoice i.account i.row g := by
  unfold charge
  rw [Node.run,Term.val]
  by_cases zero : i.row.total=0
  · rw [ite_eq_left zero,Node.run,ht]
    simp only [invoice,zero,ite_true]
  have pos := Nat.pos_of_ne_zero zero
  rw [ite_eq_right zero,Node.run,Node.run,Node.run]
  simp only [Term.val,ite_true]
  rw [negativeShift _ _ (by decide : K<R),cut _ _ typed.2.2.1 (by decide : K<R)]
  by_cases small : i.row.total<K
  · obtain ⟨big,_,_⟩ := borrow (by decide : K<R) small
    rw [takeNonzero mode big (rejects big),and_iff_right small]
    exact low _ _ _ _ _ ht (by omega) safe typed pos small
  · obtain ⟨_,fit,_⟩ := fitting typed.2.2.1 (Nat.le_of_not_gt small)
    rw [takeZero mode (Nat.not_le_of_lt fit) (fun h => small h.1),and_iff_right fit]
    exact high _ _ _ _ _ ht hg safe typed (Nat.le_of_not_gt small)

theorem verified (i : Input) (mode : Bool) (z : StepResult)
    (safe : i.account.valid) (typed : i.row.valid) :
    spec.run i mode z 0 0 ↔ z=source i := by
  have gas := safe.1
  have width : i.account.gas<R := by omega
  unfold spec source
  rw [Node.run,Node.run,Node.run,Node.run]
  simp only [Term.val,ite_true,cut i.account.gas 8360 width (by decide)]
  by_cases out : i.account.gas<8360
  · have bad := (borrow (by decide : 8360<R) out).1
    rw [takeZero mode (Nat.not_le_of_lt out) (rejects bad),and_iff_right out,
        ite_eq_left out]
  have enough := Nat.le_of_not_gt out
  obtain ⟨eq,fit,_⟩ := fitting width enough
  rw [takeNonzero mode enough (fun h => out h.1),and_iff_right fit,
      Node.run,Term.val,ite_eq_right out]
  by_cases done : i.words=0
  · simp only [done,ite_true,Node.run,Term.val,Bool.false_eq_true,ite_false,eq,
      Nat.mod_eq_of_lt (by omega : i.account.gas+700<P),
      show i.account.gas-8360+9060=i.account.gas+700 by omega]
  · rw [ite_eq_right done,ite_eq_right done]
    have ht : At i (.sub .gas (.num 8360)) (i.account.gas-8360) := fun _ _ => eq
    exact charge_correct _ _ _ _ _ ht (by omega) safe typed

#print axioms verified
end Settle
