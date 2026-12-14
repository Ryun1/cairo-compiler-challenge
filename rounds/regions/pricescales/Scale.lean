-- Load after Digits. Inclusive upper bound n on a dividend.
namespace Scale
open Ratio Weighted
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

def slots (a n d q r : Nat) : Prop :=
  if (d+1)*R<P then constraints a d q r else wide a d (n/d+1) false q r

theorem fixed (a n d q r : Nat) (hn : a≤n) (top : n<K*R) (pos : 0<d)
    (hd : d<R) (ok : n/d<R) :
    slots a n d q r ↔ q=a/d ∧ r=a%d := by
  have bound : a/d ≤ n/d := Nat.div_le_div_right hn
  have fits : a/d<R := by omega
  unfold slots
  split
  · rename_i small
    have safe (x y : Nat) (hx : x<R) (hy : y<R) : d*x+y<P := by
      have := Nat.mul_le_mul_left d (show x≤R by omega)
      omega
    constructor
    · rintro ⟨hr, ⟨c,hc,h⟩, hq, value⟩
      rw [Nat.mod_eq_of_lt (by omega)] at h
      rw [Nat.mod_eq_of_lt (safe _ _ hq hr)] at value
      have rem : r < d := by omega
      rw [←value, Nat.add_comm (d*q), Nat.add_mul_div_left _ _ pos,
          Nat.div_eq_of_lt rem, Nat.zero_add, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt rem]
      exact ⟨rfl,rfl⟩
    · rintro ⟨rfl,rfl⟩
      have rem := Nat.mod_lt a pos
      refine ⟨by omega, ⟨d - (a%d + 1), by omega, ?_⟩, fits, ?_⟩
      · rw [Nat.mod_eq_of_lt (by omega)]
        omega
      · rw [Nat.mod_eq_of_lt (safe _ _ fits (by omega)), Nat.div_add_mod]
  · rename_i big
    have cap : n/d < 2^70 := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
    exact high_checked _ _ _ _ _ _ pos hd ⟨by omega,by simp;omega⟩ fits

-- When the product with optional rounding fits a single field element
-- but its quotient might exceed R, the coarse constant can itself
-- require a quotient bound.
def two (a n d : Nat) (out : Option Nat) : Prop :=
  ∃ h r, slots a n (d*K) h r ∧
    (((h+(P-K))%P < R ∧ out = none) ∨
     ((h+(R-K))%P < R ∧ ∃ lo rem, constraints r d lo rem ∧ out = some (h*K+lo)))

theorem coarse (a n d : Nat) (hn : a≤n) (top : n<K*R)
    (pos : 0<d) (small : d<K) (out : Option Nat) :
    two a n d out ↔ out=Digits.checked (a/d) := by
  have positive : 0 < d*K := by omega
  have fit : n/(d*K) < R := (Nat.div_lt_iff_lt_mul positive).mpr (by omega)
  have high : a/(d*K)<R := (Nat.div_lt_iff_lt_mul positive).mpr (by omega)
  obtain ⟨eq,rem⟩ := Ratio.decompose a d pos
  have nonnegative : 0 ≤ a%(d*K)/d := Nat.zero_le _
  obtain ⟨success,failure⟩ := downcast _ high
  unfold two Digits.checked
  simp only [fixed _ _ _ _ _ hn top positive (by omega) fit]
  constructor
  · rintro ⟨_,_,⟨rfl,rfl⟩,tail⟩
    rcases tail with ⟨bad,rfl⟩ | ⟨good,lo,residue,proof,rfl⟩
    · have := failure.mp bad
      rw [ite_eq_right (by omega)]
    · have := success.mp good
      obtain ⟨rfl,rfl⟩ := (Ratio.checked _ _ _ _ pos (by omega) (by omega)).mp proof
      rw [ite_eq_left (by omega),eq]
  · intro h
    refine ⟨_,_,⟨rfl,rfl⟩,?_⟩
    split at h
    · right
      exact ⟨success.mpr (by omega),_,_,(Ratio.checked _ _ _ _ pos (by omega) (by omega)).mpr ⟨rfl,rfl⟩,
             by rw [←eq]; exact h⟩
    · exact Or.inl ⟨failure.mpr (by omega),h⟩

-- Full product expressed as a*K+b. The final division uses the
-- divisor-specific remainder bound instead of an entire branch range.
def combine (a n b d : Nat) (out : Option Nat) : Prop :=
  ∃ q r t u, slots a n d q r ∧ slots ((r*K+b)%P) (d*K-1) d t u ∧
    narrow (((q*K)%P+t)%P) out

theorem combined (a n b d : Nat) (hn : a≤n) (top : n<K*R) (hb : b<K)
    (pos : 0<d) (hd : d<R) (ok : n/d<R) (out : Option Nat) :
    combine a n b d out ↔ out=Digits.checked ((a*K+b)/d) := by
  have rem := Nat.mod_lt a pos
  have tail : (a%d*K+b)%P ≤ d*K-1 := by rw [Nat.mod_eq_of_lt (by omega)];omega
  have fit : (d*K-1)/d<K := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have second : (a%d*K+b)/d<R := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have first : a/d<R := Nat.lt_of_le_of_lt (Nat.div_le_div_right hn) ok
  have safe := Digits.assembled_safe a b d pos first second
  have bound : (a*K+b)/d<P := by
    rw [←Digits.assemble _ _ _ pos]
    exact Digits.safeBound _ _ first second
  unfold combine Digits.checked
  rw [←narrow_exact _ bound out,←safe]
  simp only [fixed _ _ _ _ _ hn top pos hd ok]
  constructor
  · rintro ⟨_,_,t,u,⟨rfl,rfl⟩,proof,h⟩
    rw [fixed _ _ _ _ _ tail (by omega) pos hd (by omega),
        Nat.mod_eq_of_lt (show a%d*K+b<P by omega)] at proof
    rw [proof.1] at h
    exact h
  · intro h
    refine ⟨_,_,(a%d*K+b)/d,(a%d*K+b)%d,⟨rfl,rfl⟩,?_,h⟩
    rw [fixed _ _ _ _ _ tail (by omega) pos hd (by omega),
        Nat.mod_eq_of_lt (show a%d*K+b<P by omega)]
    exact ⟨rfl,rfl⟩

#print axioms Scale.fixed
#print axioms Scale.coarse
#print axioms Scale.combined
end Scale

namespace Scale
open Ratio Weighted Digits
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

def flat (a n d : Nat) (out : Option Nat) : Prop :=
  if n/d<R then ∃ q r, slots a n d q r ∧ out=some q else Scale.two a n d out

theorem flat_exact (a n d : Nat) (hn : a≤n) (top : n<K*R)
    (pos : 0<d) (hd : d<R) (out : Option Nat) :
    flat a n d out ↔ out=Digits.checked (a/d) := by
  unfold flat
  split
  · rename_i fits
    have ok : a/d<R := Nat.lt_of_le_of_lt (Nat.div_le_div_right hn) fits
    simp [fixed _ _ _ _ _ hn top pos hd fits,Digits.checked,ok]
  · rename_i over
    have small : d<K := by
      apply Classical.byContradiction
      intro large
      have := Nat.mul_le_mul_left R (Nat.le_of_not_lt large)
      exact over ((Nat.div_lt_iff_lt_mul pos).mpr (by omega))
    exact coarse _ _ _ hn top pos small out

-- Typed narrow factor maximum m still leaves room for a full correction.
def narrowPlan (x y m d : Nat) (up : Bool) (result : Inline.Output) : Prop :=
  ∃ out, flat (numerator x y d up) (numerator (R-1) m d up) d out ∧ result=some out

theorem narrow_exact (x y m d : Nat) (up : Bool) (hx : x<R) (hy : y≤m)
    (hm : m<K) (pos : 1<d) (hd : d<R) (out : Inline.Output) :
    narrowPlan x y m d up out ↔ out=Ratio.source x y d up := by
  have prod := Nat.mul_le_mul (show x ≤ R-1 by omega) hy
  have bound := Nat.mul_le_mul_left (R-1) (show m≤K-1 by omega)
  have top : numerator (R-1) m d up < K*R := by
    unfold numerator
    split <;> omega
  have below : numerator x y d up ≤ numerator (R-1) m d up := Nat.add_le_add_right prod (if up then d-1 else 0)
  have safe : x*y<2^256 := by omega
  have noWrap : x*y+d<2^256 := by omega
  have shifted : x*y+(d-1)=x*y+d-1 := by omega
  have positive : 0<x*y+d := by omega
  have exact_source : Ratio.source x y d up = some (Digits.checked (numerator x y d up/d)) := by
    cases up <;> simp [Ratio.source,guard,safe,show d≠0 by omega,numerator,Digits.checked,noWrap,
                        positive,shifted] <;> rfl
  simp only [narrowPlan,flat_exact _ _ _ below top (by omega) hd,exact_source]
  simp

theorem upper_limit (x y : Nat) (hx : x<R) (hy : y<R) :
    upper x y ≤ K*R-2*K := by
  have high := Nat.mul_le_mul (show x/K≤K-1 by omega) (show y≤R-1 by omega)
  have lo := Nat.mod_lt x (by decide : 0<K)
  have low := Nat.mul_le_mul (show x%K≤K-1 by omega) (show y≤R-1 by omega)
  unfold upper
  omega

def highPlan (a b d : Nat) (out : Option Nat) : Prop :=
  if d<K then
    ∃ hi lo, Word.LowSplit a hi lo ∧
      if hi=0 then Scale.combine lo (R-1) b d out else out=none
  else Scale.combine a (K*R-2*K) b d out

theorem high_exact (a b d : Nat) (ha : a≤K*R-2*K) (hb : b<K)
    (pos : 0<d) (hd : d<R) (out : Option Nat) :
    highPlan a b d out ↔ out=Digits.checked ((a*K+b)/d) := by
  unfold highPlan
  split
  · rename_i small
    have field : a<P := by omega
    have evaluate : (if a/R=0 then Scale.combine (a%R) (R-1) b d out else out=none)
        ↔ out=Digits.checked ((a*K+b)/d) := by
      by_cases high : a<R
      · simp only [Nat.div_eq_of_lt high,Nat.mod_eq_of_lt high,ite_true]
        have fits := Nat.div_le_self (R-1) d
        exact Scale.combined _ _ _ _ (by omega) (by omega) hb pos hd (by omega) out
      · simp [show a/R ≠ 0 by omega,early a b d (by omega) pos small]
    constructor
    · rintro ⟨hi,lo,proof,h⟩
      obtain ⟨rfl,rfl⟩ := Word.low_unique a hi lo field proof
      exact evaluate.mp h
    · intro h
      exact ⟨_,_,Word.low_exists a field,evaluate.mpr h⟩
  · have ok := Digits.fits (K*R-2*K) d (by decide) (by omega) pos
    exact Scale.combined _ _ _ _ ha (by decide) hb pos hd ok out

def full (x y d : Nat) (out : Inline.Output) : Prop :=
  ∃ a b value, digits x y a b ∧ highPlan a b d value ∧ out=some value

theorem exact (x y d : Nat) (hx : x<R) (hy : y<R) (pos : 1<d) (hd : d<R)
    (out : Inline.Output) : full x y d out ↔ out=Ratio.source x y d false := by
  have product := Nat.mul_le_mul (show x≤R-1 by omega) (show y≤R-1 by omega)
  have safe : x*y<2^256 := by omega
  have limit := upper_limit x y hx hy
  obtain ⟨_,_,_,hb⟩ := split_bounds _ _ hx hy
  have original : Ratio.source x y d false = some (Digits.checked (x*y/d)) := by
    simp [Ratio.source,guard,safe,show d≠0 by omega,Digits.checked]
  simp only [full,original,unique _ _ _ _ hx hy]
  constructor
  · rintro ⟨_,_,v,⟨rfl,rfl⟩,h,rfl⟩
    rw [high_exact _ _ _ limit hb (by omega) hd,rebuild] at h
    rw [h]
  · rintro rfl
    exact ⟨_,_,_,⟨rfl,rfl⟩,by rw [high_exact _ _ _ limit hb (by omega) hd,rebuild],rfl⟩

#print axioms Scale.flat_exact
#print axioms Scale.narrow_exact
#print axioms Scale.high_exact
#print axioms Scale.exact
end Scale

namespace Scale
open Ratio Weighted
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

-- The two input bounds can jointly remove all digit reconstruction.
def pair (x y d cap : Nat) (root : Bool) (out : Inline.Output) : Prop :=
  if d=0 then out=none else
    ∃ q r, wide ((x*y)%P) d cap root q r ∧ out=some (some q)

theorem pair_exact (x y d n cap : Nat) (root : Bool) (bound : x*y≤n) (small : n<R)
    (hd : d<R) (hc : cap*R<P) (limits : if root then n<cap*cap else n<cap)
    (out : Inline.Output) : pair x y d cap root out ↔ out=Ratio.source x y d false := by
  have product : x*y<2^256 := by omega
  by_cases zero : d=0
  · simp [pair,Ratio.source,guard,product,zero];rfl
  have fits := Nat.div_le_self (x*y) d
  have ok : x*y/d<R := by omega
  have valid : cap_valid (x*y) d cap root := by
    refine ⟨hc,?_⟩
    split <;> split at limits <;> first | contradiction | omega
  have old : Ratio.source x y d false=some (some (x*y/d)) := by
    simp [Ratio.source,guard,product,zero,ok]
  simp only [pair,ite_eq_right zero,old,Nat.mod_eq_of_lt (show x*y<P by omega),
             high_checked _ _ _ _ _ _ (by omega) hd valid ok]
  constructor
  · rintro ⟨_,_,⟨rfl,rfl⟩,h⟩;exact h
  · intro h;exact ⟨_,_,⟨rfl,rfl⟩,h⟩

-- An exact output bound can remove the terminal split as well.
theorem upcast (q t m n : Nat) (hq : q≤m) (ht : t≤n) (fits : m*K+n<R)
    (out : Option Nat) : narrow (((q*K)%P+t)%P) out ↔ out=some (q*K+t) := by
  have ok : q*K+t<R := Nat.lt_of_le_of_lt (Nat.add_le_add (Nat.mul_le_mul_right K hq) ht) fits
  have field : q*K+t<P := Nat.lt_trans ok (by decide)
  rw [Nat.mod_add_mod,Nat.mod_eq_of_lt field,Weighted.narrow_exact _ field,ite_eq_left ok]

theorem maximum : (K*R-2*K)/(R-1)*K+((R-1)*K-1)/(R-1) = R-1 := by decide +kernel

#print axioms Scale.pair_exact
#print axioms Scale.upcast
#print axioms Scale.maximum
end Scale
