import Columns

set_option maxRecDepth 4096
namespace Vault
open Settle
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "U" => ((K-1)*(R-1) : Nat)

def ev (i : Input) (x : Term) := x.val i 0 0

def Column.valid (c : Column) (i : Input) :=
  ev i c.high/(c.count*K)<R ∧
  Weight.Valid (.quotient (Mixed.cap c.count c.lim)) (ev i c.z) R

theorem Column.pass {i mode answer c} (ok : Column.valid c i) (n : Node) :
    (c.wrap n).run i mode answer 0 0 ↔ n.run i mode answer 0 0 := by
  simp only [Column.valid, ev] at ok
  rw [Column.wrap,Node.run,Weight.gate_ok _ _ _ ok.1,Node.run,Term.val,Weight.gate_ok _ _ _ ok.2]

theorem cap_safe (c : Nat) (slim : c≤2*K+2) :
    Dynamic.Plan.bound (.quotient c) R := by
  simp only [Dynamic.Plan.bound,Dynamic.Plan.cap]
  split <;> first | contradiction | omega

theorem Column.bind (c : Column) (i : Input) (lo hi carry : Nat)
    (low : ev i c.low=lo) (high : ev i c.high=hi)
    (inbound : (c.carry.map (ev i)).getD 0 = carry)
    (m : c.count=1 ∨ c.count=2)
    (small : lo≤c.count*U) (tiny : hi≤c.count*U)
    (ok : carry≤c.lim) (limit : c.lim≤2*R-2) :
    c.valid i ∧ Mixed.row lo hi carry c.count c.lim (ev i c.word) (ev i c.next) := by
  let d := c.count*K
  let q := hi/d
  let t := hi%d
  let z := lo+K*t+carry
  let cap := Mixed.cap c.count c.lim
  have pos : 0<d := by unfold d; omega
  have word : d<2^122 := by unfold d; omega
  have fits : hi/d<R := (Nat.div_lt_iff_lt_mul pos).mpr (by unfold d; omega)
  have tlim := Nat.mod_lt hi pos
  have zlim : z≤c.count*U+K*(d-1)+c.lim := by unfold z t; omega
  have zsmall : z<P := by unfold d at *;omega
  have grows : z/R<cap := Nat.lt_succ_of_le (Nat.div_le_div_right zlim)
  have slim : cap≤2*K+2 := by unfold cap Mixed.cap; omega
  have highBound : hi<P := by omega
  have vq : ev i c.q=q := by simp only [Column.q,ev,Term.val] at *;rw [high]
  have vt : ev i c.t=t := by simp only [Column.t,ev,Term.val] at *;rw [high]
  have vz : ev i c.z=z := by
    have part : ev i (.add c.low (.mul c.t (.num K)))=lo+K*t := by
      change (ev i c.low + (ev i c.t*K)%P)%P=_
      rw [low,vt,Nat.mul_comm t,Nat.mod_eq_of_lt (by unfold z at zsmall;omega),
        Nat.mod_eq_of_lt (by unfold z at zsmall;omega)]
    unfold Column.z
    cases e : c.carry with
    | none =>
      simp [e] at inbound
      simp [part,z,←inbound]
    | some x =>
      simp [e] at inbound
      change (ev i (.add c.low (.mul c.t (.num K)))+ev i x)%P=z
      rw [part,inbound]
      exact Nat.mod_eq_of_lt zsmall
  have vn : ev i c.next=(c.count*q+z/R)%P := by
    change (ev i (if c.count=1 then c.q else .add c.q c.q) + ev i c.z/R)%P=_
    rw [vz]
    rcases m with m|m
    · simp [m,vq]
    · rw [ite_eq_right (by omega)]
      change ((ev i c.q + ev i c.q)%P + z/R)%P=_
      rw [vq,Nat.mod_add_mod,m,Nat.two_mul]
  have gate : Weight.Valid (.quotient cap) z R := by
    have fits : z/R<R := Nat.lt_of_lt_of_le grows (Nat.le_trans slim (by decide))
    exact ⟨by decide,by decide,cap_safe _ slim,grows,fits⟩
  constructor
  · unfold valid
    rw [high,vz]
    exact ⟨fits,gate⟩
  · let cells := Dynamic.expected (.quotient cap) z R 0
    refine ⟨q,t,cells,?_,?_,?_,?_⟩
    · rw [Nat.mod_eq_of_lt highBound, Ratio.checked _ _ _ _ pos word fits]
      exact ⟨rfl,rfl⟩
    · rw [show (lo+K*t+carry)%P=z from Nat.mod_eq_of_lt zsmall]
      exact (Mixed.extract z cap grows slim cells).mpr rfl
    · change ev i c.z%R=z%R
      rw [vz]
    · exact vn

#print axioms Column.bind
end Vault
