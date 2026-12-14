-- Mixed-radix decomposition with the exact quotient caps emitted by Sierra.
namespace Mixed

local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "U" => ((K-1)*(R-1) : Nat)

def cap (m lim : Nat) : Nat := (m*U + K*(m*K-1) + lim)/R+1

theorem endpoints :
    cap 1 0 = K ∧ cap 2 (R-2) = 2*K+1 ∧ cap 1 (2*R-2) = K+2 ∧
    U/K = R-K-1 ∧ 2*U/(2*K) = R-K-1 ∧
    2*U+K*(2*K-1)+(R-2) < 2^194 ∧ 2^194 < P ∧
    (R-K-1)+(K-1) = R-2 ∧
    2*(R-K-1)+2*K = 2*R-2 ∧
    (R-K-1)+(K+1) = R := by decide +kernel

def row (lo hi carry m lim word next : Nat) : Prop :=
  ∃ q t s, Ratio.constraints (hi%P) (m*K) q t ∧
    Dynamic.raw (.quotient (cap m lim)) ((lo+K*t+carry)%P) R 0 s ∧
    word=s.r ∧ next=(m*q+s.q)%P

theorem extract (x c : Nat) (fits : x/R < c) (bound : c ≤ 2*K+2) (s : Dynamic.Cells) :
    Dynamic.raw (.quotient c) x R 0 s ↔
      s=Dynamic.expected (.quotient c) x R 0 := by
  have valid : Dynamic.Plan.bound (.quotient c) R := by
    simp only [Dynamic.Plan.bound, Dynamic.Plan.cap]
    split <;> first | contradiction | omega
  rw [Dynamic.all _ _ _ _ _ (by decide) (by decide) valid]
  exact ⟨fun h => h.1, fun h => ⟨h,by omega,Or.inr fits⟩⟩

-- Each row recovers the canonical base-R digit and carry. No witness
-- is trusted, including the third and fourth cells of the divisor-R plan.
theorem row_exact (lo hi carry m lim word next : Nat) (factor : m=1 ∨ m=2)
    (low : lo ≤ m*U) (high : hi ≤ m*U) (carryOK : carry≤lim) (limit : lim≤2*R-2) :
    row lo hi carry m lim word next ↔
      word=(lo+K*hi+carry)%R ∧ next=(lo+K*hi+carry)/R := by
  have pos : 0 < m*K := by omega
  have fits : hi/(m*K)<R := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have small : m*K < 2^122 := by omega
  have r := Nat.mod_lt hi pos
  let q := hi/(m*K)
  let t := hi%(m*K)
  let z := lo+K*t+carry
  have n : z ≤ m*U+K*(m*K-1)+lim := by unfold z t; omega
  have zsmall : z < 2^194 := by omega
  have covered : z/R < cap m lim := Nat.lt_succ_of_le (Nat.div_le_div_right n)
  have bound : cap m lim ≤ 2*K+2 := by unfold cap; omega
  have step : word=z%R ∧ next=m*q+z/R ↔
      word=(lo+K*hi+carry)%R ∧ next=(lo+K*hi+carry)/R := by
    have restore : t + m*K*q = hi := Nat.mod_add_div _ _
    have original : lo+K*hi+carry = z + R*(m*q) := by
      unfold z
      rcases factor with rfl|rfl <;> omega
    rw [original, Nat.add_mul_div_left _ _ (by decide : 0<R), Nat.add_mul_mod_self_left, Nat.add_comm (z/R)]
  rw [←step]
  have sum : m*q+z/R < P := by
    have hq : q<R := fits
    rcases factor with rfl|rfl <;> omega
  unfold row
  simp only [Nat.mod_eq_of_lt (show hi<P by omega),Ratio.checked _ _ _ _ pos small fits]
  constructor
  · rintro ⟨_,_,s,⟨rfl,rfl⟩,hr,w,e⟩
    change Dynamic.raw _ (z%P) _ _ _ at hr
    rw [Nat.mod_eq_of_lt (by omega),extract z _ covered bound] at hr
    subst s
    exact ⟨w,e.trans (Nat.mod_eq_of_lt sum)⟩
  · rintro ⟨w,e⟩
    refine ⟨q,t,Dynamic.expected (.quotient (cap m lim)) z R 0,⟨rfl,rfl⟩,?_,w,
            e.trans (Nat.mod_eq_of_lt sum).symm⟩
    change Dynamic.raw _ (z%P) _ _ _
    rw [Nat.mod_eq_of_lt (by omega),extract z _ covered bound]

theorem times (x y : Nat) : x%K*y + K*(x/K*y) = x*y := by
  rw [← Nat.mul_assoc, ← Nat.add_mul, Nat.mod_add_div]

theorem bounds (x y : Nat) (hx : x<R) (hy : y<R) :
    x%K*y ≤ U ∧ x/K*y ≤ U ∧ x*y ≤ (R-1)*(R-1) := by
  have h : y ≤ R-1 := by omega
  exact ⟨Nat.mul_le_mul (by omega) h, Nat.mul_le_mul (by omega) h, Nat.mul_le_mul (by omega) h⟩

def region (a b u v w0 w1 w2 w3 : Nat) : Prop :=
  ∃ ah al bh bl c0 c1 c2, Ratio.constraints a K ah al ∧ Ratio.constraints b K bh bl ∧
    row (al*u) (ah*u) 0 1 0 w0 c0 ∧
    row (al*v+bl*u) (ah*v+bh*u) c0 2 (R-2) w1 c1 ∧
    row (bl*v) (bh*v) c1 1 (2*R-2) w2 c2 ∧ w3=c2%R

def words (a b u v w0 w1 w2 w3 : Nat) : Prop :=
  let n := (a+R*b)*(u+R*v)
  w0=n%R ∧ w1=n/R%R ∧ w2=n/R/R%R ∧ w3=n/R/R/R

theorem expand (a b u v : Nat) :
    (a+R*b)*(u+R*v) = a*u+R*(a*v+b*u+R*(b*v)) := by
  simp only [Nat.mul_add,Nat.add_mul]
  ac_rfl

set_option maxHeartbeats 1200000 in
theorem correct (a b u v w0 w1 w2 w3 : Nat) (ha : a<R) (hb : b<R) (hu : u<R) (hv : v<R) :
    region a b u v w0 w1 w2 w3 ↔ words a b u v w0 w1 w2 w3 := by
  obtain ⟨auL,auH,au⟩ := bounds a u ha hu
  obtain ⟨avL,avH,av⟩ := bounds a v ha hv
  obtain ⟨buL,buH,bu⟩ := bounds b u hb hu
  obtain ⟨bvL,bvH,bv⟩ := bounds b v hb hv
  let c0 := a*u/R
  let c1 := (a*v+b*u+c0)/R
  let c2 := (b*v+c1)/R
  have first : c0 ≤ R-2 := by unfold c0; omega
  have second : c1 ≤ 2*R-2 := by unfold c1; omega
  have last : c2 < R := by unfold c2; omega
  have row0 (c : Nat) :
      row (a%K*u) (a/K*u) 0 1 0 w0 c ↔ w0=a*u%R ∧ c=c0 := by
    rw [row_exact _ _ _ _ _ _ _ (.inl rfl) (by omega) (by omega) (by omega) (by omega),
        Nat.add_zero, times]
  have row1 (c : Nat) :
      row (a%K*v+b%K*u) (a/K*v+b/K*u) c0 2 (R-2) w1 c ↔
      w1=(a*v+b*u+c0)%R ∧ c=c1 := by
    have fst := times a v
    have snd := times b u
    have p : a%K*v+b%K*u+K*(a/K*v+b/K*u) = a*v+b*u := by omega
    rw [row_exact _ _ _ _ _ _ _ (.inr rfl) (by omega) (by omega) first (by omega),p]
  have row2 (c : Nat) :
      row (b%K*v) (b/K*v) c1 1 (2*R-2) w2 c ↔ w2=(b*v+c1)%R ∧ c=c2 := by
    rw [row_exact _ _ _ _ _ _ _ (.inl rfl) (by omega) (by omega) second (by omega),times]
  have top : (w0=a*u%R ∧ w1=(a*v+b*u+c0)%R ∧ w2=(b*v+c1)%R ∧ w3=c2%R) ↔
      words a b u v w0 w1 w2 w3 := by
    unfold words
    rw [expand, Nat.mod_eq_of_lt last]
    unfold c2 c1 c0
    simp only [Nat.add_mul_div_left _ _ (by decide : 0<R),Nat.add_mul_mod_self_left]
    omega
  rw [←top]
  unfold region
  simp only [Ratio.checked a K _ _ (by decide) (by decide) (by omega),
             Ratio.checked b K _ _ (by decide) (by decide) (by omega)]
  constructor
  · rintro ⟨_,_,_,_,x,y,z,⟨rfl,rfl⟩,⟨rfl,rfl⟩,p,q,r,t⟩
    obtain ⟨wp,rfl⟩ := (row0 x).mp p
    obtain ⟨wq,rfl⟩ := (row1 y).mp q
    obtain ⟨wr,rfl⟩ := (row2 z).mp r
    exact ⟨wp,wq,wr,t⟩
  · rintro ⟨p,q,r,t⟩
    exact ⟨_,_,_,_,c0,c1,c2,⟨rfl,rfl⟩,⟨rfl,rfl⟩,(row0 _).mpr ⟨p,rfl⟩,
      (row1 _).mpr ⟨q,rfl⟩,(row2 _).mpr ⟨r,rfl⟩,t⟩

#print axioms endpoints
#print axioms row_exact
#print axioms correct
end Mixed
