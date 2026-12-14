import ColumnProof

namespace Vault
open Settle
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "U" => ((K-1)*(R-1) : Nat)

def frame (a b u v w x y z : Nat) : Input := ⟨⟨w,x,y⟩,z,⟨a,b,u,v⟩⟩

def outcome (i : Input) (a b u v : Nat) :=
  first.valid i ∧ middle.valid i ∧ last.valid i ∧
  ev i last.next<R ∧
  Mixed.words a b u v (ev i first.word) (ev i middle.word)
    (ev i last.word) (ev i last.next)

theorem mul (i : Input) (x y : Term) (a b : Nat) (hx : ev i x=a) (hy : ev i y=b)
    (lo : a%K*b≤U) (hi : a/K*b≤U) :
    ev i (l x y)=a%K*b ∧ ev i (h x y)=a/K*b := by
  change (ev i x%K*ev i y)%P=_ ∧ (ev i x/K*ev i y)%P=_
  rw [hx,hy,Nat.mod_eq_of_lt (show a%K*b<P by omega),
    Nat.mod_eq_of_lt (show a/K*b<P by omega)]
  exact ⟨rfl,rfl⟩

theorem combine (i : Input) (x y : Term) (a b : Nat) (hx : ev i x=a) (hy : ev i y=b)
    (small : a+b≤2*U) : ev i (.add x y)=a+b := by
  change (ev i x+ev i y)%P=_
  rw [hx,hy,Nat.mod_eq_of_lt (by omega)]

theorem base_small (a u w c : Nat) (ha : a<R) (hu : u<R)
    (eq : Mixed.row (a%K*u) (a/K*u) 0 1 0 w c) : c≤R-2 := by
  obtain ⟨lo,hi,bound⟩ := Mixed.bounds a u ha hu
  have q := ((Mixed.row_exact _ _ _ _ _ _ _ (.inl rfl) lo hi
    (by decide) (by decide)).mp eq).2
  rw [q,Nat.add_zero,Mixed.times]
  omega

theorem joint_small (a b u v carry w c : Nat) (ha : a<R) (hb : b<R)
    (hu : u<R) (hv : v<R) (l0 : carry≤R-2)
    (eq : Mixed.row (a%K*v+b%K*u) (a/K*v+b/K*u) carry 2 (R-2) w c) :
    c≤2*R-2 := by
  obtain ⟨avL,avH,av⟩ := Mixed.bounds a v ha hv
  obtain ⟨buL,buH,bu⟩ := Mixed.bounds b u hb hu
  have q := ((Mixed.row_exact _ _ _ _ _ _ _ (.inr rfl) (by omega) (by omega)
    l0 (by decide)).mp eq).2
  have fst := Mixed.times a v
  have snd := Mixed.times b u
  rw [q]
  omega

theorem final_small (b v carry w c : Nat) (hb : b<R) (hv : v<R)
    (l1 : carry≤2*R-2) (eq : Mixed.row (b%K*v) (b/K*v) carry 1 (2*R-2) w c) :
    c<R := by
  obtain ⟨lo,hi,bound⟩ := Mixed.bounds b v hb hv
  have q := ((Mixed.row_exact _ _ _ _ _ _ _ (.inl rfl) lo hi
    l1 (by decide)).mp eq).2
  rw [q,Mixed.times]
  omega

theorem split (a : Nat) (ha : a<R) :
    Ratio.constraints a K (a/K) (a%K) :=
  (Ratio.checked _ _ _ _ (by decide) (by decide) (by omega)).mpr ⟨rfl,rfl⟩

set_option maxHeartbeats 1600000 in
theorem compute (a b u v w x y z : Nat) (ha : a<R) (hb : b<R) (hu : u<R) (hv : v<R) :
    outcome (frame a b u v w x y z) a b u v := by
  let i := frame a b u v w x y z
  obtain ⟨auL,auH,au⟩ := Mixed.bounds a u ha hu
  obtain ⟨avL,avH,av⟩ := Mixed.bounds a v ha hv
  obtain ⟨buL,buH,bu⟩ := Mixed.bounds b u hb hu
  obtain ⟨bvL,bvH,bv⟩ := Mixed.bounds b v hb hv
  obtain ⟨la,ha'⟩ := mul i .amount .total a u rfl rfl auL auH
  obtain ⟨lb,hb'⟩ := mul i .amount .bps a v rfl rfl avL avH
  obtain ⟨lc,hc'⟩ := mul i .units .total b u rfl rfl buL buH
  obtain ⟨ld,hd'⟩ := mul i .units .bps b v rfl rfl bvL bvH
  have s0 : a%K*v+b%K*u≤2*U := by omega
  have s1 : a/K*v+b/K*u≤2*U := by omega
  have ls := combine i _ _ _ _ lb lc s0
  have hs := combine i _ _ _ _ hb' hc' s1
  obtain ⟨g0,r0⟩ := first.bind i _ _ 0 la ha' rfl (.inl rfl) auL auH (by decide) (by decide)
  let c0 := ev i first.next
  have l0 : c0≤R-2 := base_small a u _ _ ha hu r0
  obtain ⟨g1,r1⟩ := middle.bind i _ _ c0 ls hs rfl (.inr rfl) s0 s1 l0 (by decide)
  let c1 := ev i middle.next
  have l1 : c1≤2*R-2 := joint_small a b u v _ _ _ ha hb hu hv l0 r1
  obtain ⟨g2,r2⟩ := last.bind i _ _ c1 ld hd' rfl (.inl rfl) bvL bvH l1 (by decide)
  have l2 : ev i last.next<R := final_small b v _ _ _ hb hv l1 r2
  refine ⟨g0,g1,g2,l2,(Mixed.correct _ _ _ _ _ _ _ _ ha hb hu hv).mp ?_⟩
  exact ⟨a/K,a%K,b/K,b%K,c0,c1,ev i last.next, split a ha,split b hb,
    r0,r1,r2,(Nat.mod_eq_of_lt l2).symm⟩

#print axioms compute
end Vault
