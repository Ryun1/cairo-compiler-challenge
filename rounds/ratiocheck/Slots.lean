import Ratio

-- A division allocates exactly four AP slots in this order. Only s.q and
-- s.r are hinted. We impose no honesty assumption on either of them.
namespace Slots
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)

structure Cells where
  q : Nat
  r : Nat
  shift : Nat
  prod : Nat

def raw (n d : Nat) (s : Cells) : Prop :=
  s.r < R ∧ s.shift = (s.r + (R-d)) % P ∧ s.shift < R ∧
  s.q < R ∧ s.prod = (d*s.q) % P ∧ n = (s.prod + s.r) % P

def normal (n d : Nat) : Cells :=
  ⟨n/d, n%d, n%d + (R-d), d*(n/d)⟩

-- No prior bound on n, n/d, the quotient or the remainder is assumed.
theorem division (n d : Nat) (s : Cells) (pos : 0 < d) (small : d < 2^122) :
    raw n d s ↔ s = normal n d ∧ n/d < R := by
  have fit (q : Nat) (hq : q < R) : d*q + R < P := by
    have := Nat.mul_le_mul (show d ≤ 2^122 by omega) (show q ≤ R by omega)
    omega
  rcases s with ⟨q,r,k,p⟩
  simp only [raw,normal,Cells.mk.injEq]
  constructor
  · rintro ⟨hr,rfl,hs,hq,rfl,eq⟩
    have := fit q hq
    rw [Nat.mod_eq_of_lt (by omega)] at hs
    have lt : r < d := by omega
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt (by omega)] at eq
    subst n
    rw [Nat.add_comm (d*q),Nat.add_mul_div_left _ _ pos,
      Nat.div_eq_of_lt lt,Nat.add_mul_mod_self_left,Nat.mod_eq_of_lt lt,
      Nat.zero_add,Nat.mod_eq_of_lt (by omega : r+(R-d)<P),
      Nat.mod_eq_of_lt (by omega : d*q<P)]
    exact ⟨⟨rfl,rfl,rfl,rfl⟩,hq⟩
  · rintro ⟨⟨rfl,rfl,rfl,rfl⟩,hq⟩
    have hr := Nat.mod_lt n pos
    have := fit (n/d) hq
    refine ⟨by omega, (Nat.mod_eq_of_lt (by omega)).symm, by omega, hq,
      (Nat.mod_eq_of_lt (by omega)).symm, ?_⟩
    rw [Nat.mod_eq_of_lt (by omega),Nat.div_add_mod]

def input (x y d : Nat) (up : Bool) : Nat :=
  ((x*y)%P + if up then d-1 else 0)%P

theorem product {x y d : Nat} (ok : Ratio.Inputs x y d) (up : Bool) :
    input x y d up = Ratio.numerator x y d up := by
  have h := (Ratio.specification ok up).1
  unfold input
  rw [Nat.mod_add_mod]
  exact Nat.mod_eq_of_lt (show Ratio.numerator x y d up < P by omega)

theorem direct {x y d : Nat} (ok : Ratio.Inputs x y d) (up : Bool) (rate : y ≤ d)
    (s : Cells) : raw (input x y d up) d s ↔
      s = normal (Ratio.numerator x y d up) d ∧
      Ratio.source x y d up = some (some s.q) := by
  have nz := ok.nonzero
  have small := ok.small
  have pos : 0 < d := by omega
  have fits : Ratio.numerator x y d up / d < R := by
    apply (Nat.div_lt_iff_lt_mul pos).2
    have a := Nat.mul_le_mul_left x rate
    have b := Nat.mul_le_mul_right d (show x+1 ≤ R by have := ok.amount; omega)
    rw [Nat.add_mul,Nat.one_mul] at b
    unfold Ratio.numerator
    split <;> omega
  rw [product ok,division _ _ _ pos (by omega),(Ratio.specification ok up).2,
      ite_eq_left fits]
  apply and_congr_right
  intro eq
  subst s
  exact iff_of_true fits rfl

-- A strict cap below d also permits a caller's checked increment.
theorem increment {x y d : Nat} (ok : Ratio.Inputs x y d) (up : Bool)
    (rate : y < d) : Ratio.numerator x y d up / d + 1 < R := by
  have nz := ok.nonzero
  have small := ok.small
  have a := Nat.mul_le_mul (show x ≤ R-1 by have := ok.amount; omega)
                           (show y ≤ d-1 by omega)
  rw [Nat.mul_sub,Nat.mul_one] at a
  have b : Ratio.numerator x y d up / d < R-1 := by
    apply (Nat.div_lt_iff_lt_mul (show 0 < d by omega)).2
    have z := Nat.mul_le_mul_left (R-1) (show 1 ≤ d by omega)
    rw [Nat.mul_one] at z
    unfold Ratio.numerator
    split <;> omega
  omega

-- The conditional jump uses field nonzeroness alone. A prover may set
-- flag to any field element. Failure consumes no low-stage cells.
def two (n d : Nat) (high : Cells) (flag mark : Nat) (next : Option Cells)
    (out : Option Nat) (used : Nat) : Prop :=
  raw n (d*K) high ∧
  if flag = 0 then
    high.q = (mark+K)%P ∧ mark<R ∧ next=none ∧ out=none ∧ used=4
  else
    mark=(high.q+(R-K))%P ∧ mark<R ∧
      ∃ low, raw high.r d low ∧ next=some low ∧
             out=some (((high.q*K)%P + low.q)%P) ∧ used=7

def expected (n d : Nat) (high : Cells) (flag mark : Nat) (next : Option Cells)
    (out : Option Nat) (used : Nat) : Prop :=
  high = normal n (d*K) ∧
  if flag = 0 then
    R ≤ n/d ∧ mark=n/(d*K)-K ∧ next=none ∧ out=none ∧ used=4
  else
    n/d<R ∧ mark=n/(d*K)+(R-K) ∧ next=some (normal (n%(d*K)) d) ∧
    out=some (n/d) ∧ used=7

theorem dual (n d : Nat) (size : n < R*K) (pos : 0 < d) (small : d < 2^58)
    (h : Cells) (f m : Nat) (l : Option Cells) (o : Option Nat) (u : Nat) :
    two n d h f m l o u ↔ expected n d h f m l o u := by
  have high : n/(d*K)<R := (Nat.div_lt_iff_lt_mul (show 0<d*K by omega)).2 (by omega)
  obtain ⟨decomp,rem⟩ := Ratio.decompose n d pos
  have nn := Nat.zero_le (n%(d*K)/d)
  have low : (n%(d*K))/d<R := by omega
  unfold two expected
  rw [division _ _ _ (by omega) (by omega),and_iff_left high]
  apply and_congr_right
  intro eh
  subst h
  simp only [normal]
  split
  · constructor
    · rintro ⟨eq,hm,tail⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      exact ⟨by omega,by omega,tail⟩
    · rintro ⟨large,eq,tail⟩
      refine ⟨?_,by omega,tail⟩
      rw [Nat.mod_eq_of_lt (by omega)]
      omega
  · rw [Nat.mod_eq_of_lt (by omega)]
    simp only [division _ _ _ pos (by omega), and_iff_left low, exists_eq_left]
    simp only [normal]
    have reduced : ((n/(d*K)*K)%P+n%(d*K)/d)%P=n/d := by
      rw [Nat.mod_add_mod,←decomp,Nat.mod_eq_of_lt (by omega)]
    rw [reduced]
    constructor
    · rintro ⟨eq,hm,tail⟩
      exact ⟨by omega,eq,tail⟩
    · rintro ⟨fits,eq,tail⟩
      exact ⟨eq,by omega,tail⟩

theorem correct {x y d : Nat} (ok : Ratio.Inputs x y d) (up : Bool)
    (h : Cells) (f m : Nat) (l : Option Cells) (o : Option Nat) (u : Nat)
    (proof : two (input x y d up) d h f m l o u) :
    Ratio.source x y d up = some o := by
  obtain ⟨size,result⟩ := Ratio.specification ok up
  rw [product ok,dual _ _ size (by have := ok.nonzero; omega) ok.small] at proof
  rw [result]
  rcases proof with ⟨_,tail⟩
  split at tail
  · rw [ite_eq_right (Nat.not_lt.mpr tail.1),tail.2.2.2.1]
  · rw [ite_eq_left tail.1,tail.2.2.2.1]

-- Construct a complete normal execution using the actual comparison hint.
def hint (q : Nat) : Nat := if R ≤ (q+(P-K))%P then 1 else 0

theorem complete (n d : Nat) (size : n < R*K) (pos : 0 < d) (small : d < 2^58) :
    ∃ m l o u, two n d (normal n (d*K)) (hint (n/(d*K))) m l o u := by
  have high : n/(d*K)<R := (Nat.div_lt_iff_lt_mul (show 0<d*K by omega)).2 (by omega)
  obtain ⟨decomp,rem⟩ := Ratio.decompose n d pos
  have nn := Nat.zero_le (n%(d*K)/d)
  have flag := (Ratio.downcast _ high).2
  simp only [dual n d size pos small,expected,hint, true_and]
  by_cases overflow : K ≤ n/(d*K)
  · rw [ite_eq_right (Nat.not_le.mpr (flag.mpr overflow))]
    exact ⟨_,_,_,_,by omega,rfl,rfl,rfl,rfl⟩
  · rw [ite_eq_left (Nat.le_of_not_gt (fun h => overflow (flag.mp h)))]
    exact ⟨_,_,_,_,by omega,rfl,rfl,rfl,rfl⟩

#print axioms division
#print axioms product
#print axioms direct
#print axioms increment
#print axioms dual
#print axioms correct
#print axioms complete

end Slots
