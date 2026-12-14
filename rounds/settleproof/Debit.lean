import Billing

namespace Settle
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "D" => (10000 : Nat)

theorem pay_correct (i : Input) (mode : Bool) (z : StepResult) (h l : Nat)
    (t u v : Term) (g c d used : Nat) (ht : At i t g) (hu : At i u c) (hv : At i v d)
    (safe : i.account.valid) (hg : g<K) (hc : c<R) (hd : d<R) :
    (debit t u v used).run i mode z h l ↔ z=pay i.account g c d used := by
  unfold At at ht hu hv
  unfold debit
  simp only [Node.run,Term.val,ht,hu,hv,Bool.false_eq_true,ite_false,ite_true]
  by_cases negative : c<d
  · obtain ⟨wide,fit,_⟩ := borrow hd negative
    rw [takeZero mode (Nat.not_lt_of_le wide) (rejects wide),and_iff_right fit]
    simp only [pay,negative,ite_true]
  have enough := Nat.le_of_not_gt negative
  obtain ⟨eq,fit,wide⟩ := fitting hc enough
  rw [takeNonzero mode fit (rejects wide),and_iff_right fit,eq]
  by_cases need : i.account.low<c-d
  · obtain ⟨big,valid,wrapped⟩ := borrow (show c-d<R by omega) need
    rw [takeZero mode (Nat.not_lt_of_le big) (rejects big),and_iff_right valid,
        wrapped,debit_high _ _ _ enough hc need]
    by_cases noHigh : i.account.high=0
    · simp [noHigh]
    · have dec := (fitting safe.2.2 (show 1≤i.account.high by omega)).1
      simp [noHigh,dec]
  · have avail := Nat.le_of_not_gt need
    obtain ⟨left,good,bad⟩ := fitting safe.2.1 avail
    rw [takeNonzero mode good (rejects bad),and_iff_right good,left,
        Nat.mod_eq_of_lt (by omega : g+300<P),debit_low _ _ _ enough safe avail]

theorem reduction (n : Nat) (size : n<R*K) :
    n/(D*K)<R ∧ n%(D*K)/D<R ∧ (n/(D*K)<K ↔ n/D<R) ∧
    ((n/(D*K)*K)%P+n%(D*K)/D)%P=n/D := by
  obtain ⟨dec,fit⟩ := Ratio.decompose n D (by decide)
  have small := Nat.div_le_self n D
  rw [Nat.mod_add_mod,←dec,Nat.mod_eq_of_lt (by omega : n/D<P)]
  omega

theorem rebate_correct (i : Input) (mode : Bool) (z : StepResult) (h l : Nat)
    (t u : Term) (g c used : Nat) (ht : At i t g) (hu : At i u c)
    (safe : i.account.valid) (hg : g<K) (hc : c<R) (rate : i.row.bps<2^16) :
    (rebate t u used).run i mode z h l ↔ z=applyDiscount i.account g c i.row.bps used := by
  let n := c*i.row.bps
  let left := n/(D*K)
  have size : n<R*K := Dynamic.Stake.numerator _ _ hc (by omega)
  obtain ⟨highFits,lowFits,narrow,recombine⟩ := reduction n size
  let product := Term.mul u .bps
  have hp : At i product n := by
    intro j k
    rw [show product=Term.mul u .bps by rfl,Term.val,hu,Term.val]
    exact Nat.mod_eq_of_lt (show n<P by omega)
  let hiPart := Term.div product (.num (D*K))
  let loPart := Term.rem product (.num (D*K))
  let val := Term.add (.mul hiPart (.num K)) (.div loPart (.num D))
  have tail : At i loPart (n%(D*K)) := by
    intro a b
    unfold loPart
    rw [Term.val,hp,Term.val]
  have exactValue : At i val (n/D) := by
    intro a b
    unfold val
    simp only [hiPart,loPart,Term.val,show ∀ a b, product.val i a b=n from hp,recombine]
  unfold rebate
  rw [Node.run,hp,Weight.gate_ok _ _ _ highFits,Node.run,Node.run,Node.run,Node.run]
  have amountValue : ∀ a b, u.val i a b=c := hu
  have prodEq : (c*i.row.bps)%P=n := Nat.mod_eq_of_lt (by omega)
  simp only [Term.val,amountValue,prodEq,ite_true]
  rw [negativeShift _ _ (by decide : K<R),cut _ _ highFits (by decide : K<R)]
  by_cases valid : left<K
  · obtain ⟨big,_,_⟩ := borrow (by decide : K<R) valid
    rw [takeNonzero mode big (rejects big),and_iff_right valid,Node.run,tail,
        Weight.gate_ok _ _ _ lowFits]
    have fits := narrow.mp valid
    rw [pay_correct _ _ _ _ _ _ _ _ _ _ _ _ ht hu exactValue safe hg hc fits]
    unfold applyDiscount
    rw [ite_eq_left fits]
  · obtain ⟨_,fit,_⟩ := fitting highFits (Nat.le_of_not_gt valid)
    rw [takeZero mode (Nat.not_le_of_lt fit) (fun a => valid a.1),and_iff_right fit,ht]
    unfold applyDiscount
    rw [ite_eq_right (fun good => valid (narrow.mpr good))]

#print axioms pay_correct
#print axioms rebate_correct
end Settle
