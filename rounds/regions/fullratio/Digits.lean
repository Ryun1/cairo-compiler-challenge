-- Load after Ratio, Word and Weighted. All endpoints are inclusive.
namespace Digits
open Ratio Weighted
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)
local notation "C" => (2^96 : Nat)

-- Exact interval endpoints of the Sierra products before and after
-- splitting the low factor at K. The last conservative bound is 193 bits.
theorem endpoints :
    (K-1)*(R-1) < K*R ∧
    (K-1)*(R-1)+(K-1)*(R-1)/K = K*R-2*K ∧
    (R-2)*K+(K-1) = K*R-K-1 ∧
    (K-2)*K+(K-1) < R ∧
    (R-1)*K+(R-1) < 2^193 ∧ 2^193 < P ∧
    (C-1)^2 ≤ K*R-2*K ∧ K*R < C^2+1 := by decide +kernel

def upper (x y : Nat) := (x/K)*y + (x%K)*y/K
def lower (x y : Nat) := (x%K)*y%K

theorem rebuild (x y : Nat) : upper x y * K + lower x y = x*y := by
  unfold upper lower
  rw [Nat.add_mul, Nat.add_assoc, Nat.mul_comm (_/K) K, Nat.add_comm (K * (_/K)),
      Nat.mod_add_div,Nat.mul_comm (_ * y),← Nat.mul_assoc,← Nat.add_mul,
      Nat.add_comm,Nat.mod_add_div]

theorem split_bounds (x y : Nat) (hx : x < R) (hy : y < R) :
    x/K < K ∧ x%K*y < K*R ∧ upper x y < K*R ∧ lower x y < K := by
  have short : x/K < K := by omega
  have low := Nat.mod_lt x (by decide : 0<K)
  have left := Nat.mul_le_mul (show x/K ≤ K-1 by omega) (show y ≤ R-1 by omega)
  have right := Nat.mul_le_mul (show x%K ≤ K-1 by omega) (show y ≤ R-1 by omega)
  unfold upper lower
  exact ⟨short,by omega,by omega,Nat.mod_lt _ (by decide)⟩

def digits (x y a b : Nat) : Prop :=
  ∃ hi lo carry, constraints x K hi lo ∧ constraints (lo*y%P) K carry b ∧
    a=((hi*y)%P+carry)%P

theorem unique (x y a b : Nat) (hx : x<R) (hy : y<R) :
    digits x y a b ↔ a=upper x y ∧ b=lower x y := by
  obtain ⟨small,lo,hi,_⟩ := split_bounds _ _ hx hy
  have eq : ((x/K*y)%P+x%K*y/K)%P = upper x y := by
    rw [Nat.mod_add_mod]
    exact Nat.mod_eq_of_lt (by unfold upper at hi; omega)
  have first (q r : Nat) := Ratio.checked x K q r (hd := by decide) (small := by decide) (fits := by omega)
  have second (q r : Nat) := Ratio.checked (x%K*y) K q r (hd := by decide) (small := by decide) (fits := by omega)
  unfold digits
  simp only [first]
  constructor
  · rintro ⟨_,_,c,⟨rfl,rfl⟩,split,e⟩
    rw [Nat.mod_eq_of_lt (by omega),second] at split
    obtain ⟨rfl,hb⟩ := split
    exact ⟨e.trans eq,hb⟩
  · rintro ⟨rfl,rfl⟩
    exact ⟨_,_,x%K*y/K,⟨rfl,rfl⟩,by rw [Nat.mod_eq_of_lt (by omega),second];exact ⟨rfl,rfl⟩,eq.symm⟩

theorem assemble (a b d : Nat) (pos : 0<d) :
    a/d*K + (a%d*K+b)/d = (a*K+b)/d := by
  have step : a*K+b = (a%d*K+b) + d*(a/d*K) := by
    rw [←Nat.mul_assoc,Nat.add_right_comm (a%d*K),←Nat.add_mul,Nat.mod_add_div]
  rw [step,Nat.add_mul_div_left _ _ pos,Nat.add_comm]

theorem assembled_safe (a b d : Nat) (pos : 0<d)
    (fits : a/d<R) (tail : (a%d*K+b)/d<R) :
    narrow (((a/d*K)%P+(a%d*K+b)/d)%P) = narrow ((a*K+b)/d) := by
  rw [Nat.mod_add_mod, Nat.mod_eq_of_lt (by omega),assemble _ _ _ pos]

def divide (a d q r : Nat) : Prop :=
  if d<K then constraints a d q r else wide a d C true q r

theorem fits (a d : Nat) (ha : a<K*R) (short : d<K → a<R) (pos : 0<d) :
    a/d<R := by
  by_cases h : d<K
  · exact Nat.lt_of_le_of_lt (Nat.div_le_self _ _) (short h)
  · apply (Nat.div_lt_iff_lt_mul pos).mpr
    have bound := Nat.mul_le_mul_left R (Nat.le_of_not_lt h)
    omega

theorem division (a d q r : Nat) (ha : a<K*R) (short : d<K → a<R)
    (pos : 0<d) (hd : d<R) :
    divide a d q r ↔ q=a/d ∧ r=a%d := by
  have ok := fits a d ha short pos
  unfold divide
  split
  · exact Ratio.checked a d q r pos (by omega) ok
  · have cap : cap_valid a d C true := ⟨by decide,by simp;omega⟩
    exact high_checked a d C true q r pos hd cap ok

def combine (a b d : Nat) (out : Option Nat) : Prop :=
  ∃ q r t u, divide a d q r ∧ divide ((r*K+b)%P) d t u ∧
    narrow (((q*K)%P+t)%P) out

def checked (n : Nat) := if n<R then some n else none

theorem safeBound (m n : Nat) (hm : m<R) (hn : n<R) : m*K+n<P := by omega

theorem combined (a b d : Nat) (ha : a<K*R) (hb : b<K) (short : d<K → a<R)
    (pos : 0<d) (hd : d<R) (out : Option Nat) :
    combine a b d out ↔ out = checked ((a*K+b)/d) := by
  have rem := Nat.mod_lt a pos
  have tail : a%d*K+b < K*R := by omega
  have low : d<K → a%d*K+b < R := by omega
  have safe : (a%d*K+b)%P = a%d*K+b := Nat.mod_eq_of_lt (by omega)
  have first := fits a d ha short pos
  have second := fits _ _ tail low pos
  have n := assembled_safe a b d pos first second
  have limit : (a*K+b)/d < P := by
    rw [←assemble _ _ _ pos]
    exact safeBound _ _ first second
  unfold checked
  rw [←narrow_exact _ limit out, ←n]
  unfold combine
  simp only [division _ _ _ _ ha short pos hd]
  constructor
  · rintro ⟨_,_,t,u,⟨rfl,rfl⟩,secondDiv,final⟩
    rw [safe,division _ _ _ _ tail low pos hd] at secondDiv
    obtain ⟨rfl,_⟩ := secondDiv
    exact final
  · intro h
    exact ⟨_,_,_,_,⟨rfl,rfl⟩,
      by rw [safe,division _ _ _ _ tail low pos hd]; exact ⟨rfl,rfl⟩,h⟩

-- For small d, high digit a at least R proves overflow even with b=0.
theorem early (a b d : Nat) (h : a ≥ R) (pos : 0<d) (small : d<K) :
    checked ((a*K+b)/d) = none := by
  have over : R ≤ (a*K+b)/d := (Nat.le_div_iff_mul_le pos).mpr (by omega)
  simp [checked,Nat.not_lt.mpr over]

def plan (a b d : Nat) (out : Option Nat) : Prop :=
  ((d+(R-K))%P<R ∧ ∃ hi lo, Word.LowSplit a hi lo ∧
    if hi=0 then combine lo b d out else out=none) ∨
  ((d+(P-K))%P<R ∧ combine a b d out)

theorem planExact (a b d : Nat) (ha : a<K*R) (hb : b<K) (pos : 0<d)
    (hd : d<R) (out : Option Nat) :
    plan a b d out ↔ out = checked ((a*K+b)/d) := by
  obtain ⟨small,large⟩ := Ratio.downcast d hd
  have field : a<P := by omega
  by_cases below : d<K
  · simp only [plan,small,large,below,Nat.not_le.mpr below,true_and,false_and,or_false]
    have evaluate : (if a/R=0 then combine (a%R) b d out else out=none)
        ↔ out = checked ((a*K+b)/d) := by
      by_cases high : a<R
      · simp only [Nat.div_eq_of_lt high,Nat.mod_eq_of_lt high,ite_true]
        exact combined a b d ha hb (fun _ => high) pos hd out
      · simp [show a/R ≠ 0 by omega,early a b d (by omega) pos below]
    constructor
    · rintro ⟨hi,lo,proof,h⟩
      obtain ⟨rfl,rfl⟩ := Word.low_unique a hi lo field proof
      exact evaluate.mp h
    · intro h
      exact ⟨_,_,Word.low_exists a field,evaluate.mpr h⟩
  · simp [plan,small,large,below,Nat.le_of_not_lt below]
    exact combined a b d ha hb (by omega) pos hd out

def runtime (x y d : Nat) (out : Option (Option Nat)) : Prop :=
  if d=0 then out=none else
    ∃ a b value, digits x y a b ∧ plan a b d value ∧ out=some value

theorem exact (x y d : Nat) (hx : x<R) (hy : y<R) (hd : d<R)
    (out : Option (Option Nat)) :
    runtime x y d out ↔ out=Ratio.source x y d false := by
  have full := Nat.mul_le_mul (show x≤R-1 by omega) (show y≤R-1 by omega)
  have product : x*y<2^256 := by omega
  obtain ⟨_,_,ha,hb⟩ := split_bounds _ _ hx hy
  by_cases zero : d=0
  · simp [runtime,Ratio.source,guard,product,zero];rfl
  have pos : 0<d := by omega
  have old : Ratio.source x y d false = some (checked (x*y/d)) := by
    simp [Ratio.source,guard,product,zero,checked]
  rw [old]
  simp only [runtime,ite_eq_right zero]
  constructor
  · rintro ⟨a,b,result,proof,h,rfl⟩
    obtain ⟨rfl,rfl⟩ := (unique x y a b hx hy).mp proof
    rw [planExact _ _ _ ha hb pos hd,rebuild] at h
    rw [h]
  · rintro rfl
    exact ⟨_,_,_,(unique x y _ _ hx hy).mpr ⟨rfl,rfl⟩,
      by rw [planExact _ _ _ ha hb pos hd,rebuild],rfl⟩

#print axioms Digits.endpoints
#print axioms Digits.unique
#print axioms Digits.combined
#print axioms Digits.early
#print axioms Digits.exact
end Digits

theorem Digits.context {S V} (c : Inline.Caller S V) (v bad : V) (x y d : Nat)
    (hx : x < 2^128) (hy : y < 2^128) (hd : d < 2^128) :
    Inline.lowered c (Digits.runtime x y d) v ↔ v=Inline.original c x y d bad :=
  Inline.preserves c v bad x y d hx hy _ (Digits.exact _ _ _ hx hy hd)

#print axioms Digits.context
