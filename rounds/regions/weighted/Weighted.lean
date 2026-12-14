-- Reuse Ratio.constraints and Word.LowSplit to specify every hint.
namespace Weighted
open Ratio
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

-- The actual backend chooses either KnownSmallQuotient (false)
-- or KnownSmallLhs (true). The hypotheses on its cap are explicit.
def cap_valid (a d cap : Nat) (root : Bool) : Prop :=
  cap*R < P ∧ if root then a < cap*cap else a/d < cap

def shift (n cap : Nat) := (n + (R - cap)) % P < R

def wide (a d cap : Nat) (root : Bool) (q r : Nat) : Prop :=
  constraints a d q r ∧ (shift q cap ∨ (root ∧ shift d cap))

theorem shifted (n cap : Nat) (bounded : n < R) (small : cap*R < P) :
    shift n cap ↔ n < cap := by
  unfold shift
  rw [Nat.mod_eq_of_lt (by omega)]
  omega

theorem safe (d q r cap : Nat) (hd : d < R) (hq : q < R) (hr : r < R)
    (small : cap*R < P) (limit : q < cap ∨ d < cap) : d*q+r < P := by
  rcases limit with l|l
  · have := Nat.mul_le_mul (show d ≤ R by omega) (show q ≤ cap-1 by omega)
    rw [Nat.mul_sub,Nat.mul_one] at this
    omega
  · have := Nat.mul_le_mul (show d ≤ cap-1 by omega) (show q ≤ R by omega)
    rw [Nat.sub_mul,Nat.one_mul] at this
    omega

-- This implication is valid for arbitrary DivMod and comparison hints.
theorem high_checked (a d cap : Nat) (root : Bool) (q r : Nat)
    (pos : 0 < d) (hd : d < R) (admissible : cap_valid a d cap root)
    (fits : a/d < R) :
    wide a d cap root q r ↔ q=a/d ∧ r=a%d := by
  obtain ⟨small,upper⟩ := admissible
  constructor
  · rintro ⟨⟨hr, ⟨c,hc,h⟩, hq, val⟩, tests⟩
    rw [shifted _ _ hq small, shifted _ _ hd small] at tests
    rw [Nat.mod_eq_of_lt (by omega)] at h
    have trial : q < cap ∨ d < cap := tests.imp_right (fun z => z.2)
    rw [Nat.mod_eq_of_lt (safe _ _ _ _ hd hq hr small trial)] at val
    have rem : r < d := by omega
    rw [←val,Nat.add_comm (d*q),Nat.add_mul_div_left _ _ pos,
        Nat.div_eq_of_lt rem,Nat.zero_add,Nat.add_mul_mod_self_left,Nat.mod_eq_of_lt rem]
    exact ⟨rfl,rfl⟩
  · rintro ⟨rfl,rfl⟩
    have rem := Nat.mod_lt a pos
    have tests : a/d < cap ∨ (root ∧ d < cap) := by
      split at upper
      · rename_i useRoot
        by_cases h : d < cap
        · exact .inr ⟨useRoot,h⟩
        · exact .inl ((Nat.div_lt_iff_lt_mul pos).mpr
            (Nat.lt_of_lt_of_le upper (Nat.mul_le_mul_left cap (by omega))))
      · exact .inl upper
    have trial := tests.imp_right (fun z => z.2)
    have noWrap := safe d (a/d) (a%d) cap hd fits (by omega) small trial
    refine ⟨⟨by omega, ⟨d-(a%d+1), by omega,?_⟩, fits, ?_⟩, ?_⟩
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt noWrap, Nat.div_add_mod]
    · rw [shifted _ _ fits small,shifted _ _ hd small]
      exact tests

theorem big_enough (x y d : Nat) (hx : x < R) (hy : y < K) (large : K ≤ d) :
    x*y/d < R := by
  have bound := Nat.mul_le_mul (show x ≤ R by omega) (show y ≤ K-1 by omega)
  exact (Nat.div_lt_iff_lt_mul (by omega : 0 < d)).mpr (by omega)

def narrow (v : Nat) (out : Option Nat) : Prop :=
  ∃ hi lo, Word.LowSplit v hi lo ∧ out = if hi=0 then some lo else none

theorem narrow_exact (v : Nat) (small : v < P) (out : Option Nat) :
    narrow v out ↔ out = if v<R then some v else none := by
  have eq : (if v/R=0 then some (v%R) else none) =
      (if v<R then some v else none) := by
    by_cases fits : v<R
    · simp [fits, Nat.div_eq_of_lt fits,Nat.mod_eq_of_lt fits]
    · simp [fits,show v/R≠0 by omega]
  constructor
  · rintro ⟨h,l,data,rfl⟩
    obtain ⟨rfl,rfl⟩ := Word.low_unique _ _ _ small data
    exact eq
  · intro result
    exact ⟨_,_,Word.low_exists _ small,result.trans eq.symm⟩

def low (x y d : Nat) (out : Option Nat) : Prop :=
  ∃ q r t u, constraints x d q r ∧ constraints (r*y%P) d t u ∧
    narrow (((q*y)%P + t)%P) out

theorem decompose (x y d : Nat) (hd : 0 < d) :
    (x/d)*y + ((x%d)*y)/d = (x*y)/d := by
  have step : x*y = (x%d)*y + d*((x/d)*y) := by
    rw [←Nat.mul_assoc,←Nat.add_mul,Nat.mod_add_div]
  rw [step,Nat.add_mul_div_left _ _ hd,Nat.add_comm]

theorem low_checked (x y d : Nat) (hx : x < R) (hy : y < K)
    (pos : 0 < d) (small : d < K) (out : Option Nat) :
    low x y d out ↔ out = if (x*y)/d < R then some ((x*y)/d) else none := by
  have bound := Nat.mul_le_mul (show x ≤ R by omega) (show y ≤ K by omega)
  have rem := Nat.mod_lt x pos
  have hn := Nat.mul_le_mul (show x%d ≤ K-1 by omega) (show y ≤ K-1 by omega)
  have hr : x%d*y < R := by omega
  have smallD : d < 2^122 := by omega
  have hxq := Nat.lt_of_le_of_lt (Nat.div_le_self x d) hx
  have he := Nat.lt_of_le_of_lt (Nat.div_le_self (x%d*y) d) hr
  have hq := Nat.div_le_self (x*y) d
  have final : (x/d*y%P + (x%d*y)/d)%P = (x*y)/d := by
    rw [Nat.mod_add_mod,decompose _ _ _ pos,Nat.mod_eq_of_lt (by omega)]
  constructor
  · rintro ⟨q,r,t,u,first,second,guard⟩
    obtain ⟨rfl,rfl⟩ := (Ratio.checked x d _ _ pos smallD hxq).mp first
    rw [Nat.mod_eq_of_lt (by omega : x%d*y < P)] at second
    obtain ⟨rfl,rfl⟩ := (Ratio.checked _ _ _ _ pos smallD he).mp second
    rw [final] at guard
    exact (narrow_exact _ (by omega) _).mp guard
  · intro eq
    refine ⟨_,_,(x%d*y)/d,(x%d*y)%d,(Ratio.checked x d _ _ pos smallD hxq).mpr ⟨rfl,rfl⟩,
            ?_,?_⟩
    · rw [Nat.mod_eq_of_lt (by omega : x%d*y < P)]
      exact (Ratio.checked _ _ _ _ pos smallD he).mpr ⟨rfl,rfl⟩
    · rw [final]
      exact (narrow_exact _ (by omega) _).mpr eq

-- none is the original zero panic. some none is an out-of-range
-- quotient, which the caller can inspect before choosing its response.
def runtime (x y d cap : Nat) (root : Bool) (result : Option (Option Nat)) : Prop :=
  if d=0 then result=none else
    ((d+(R-K))%P<R ∧ ∃ out, low x y d out ∧ result=some out) ∨
    ((d+(P-K))%P<R ∧ ∃ q r, wide (x*y%P) d cap root q r ∧ result=some (some q))

theorem exact (x y d cap : Nat) (root : Bool) (hx : x < R) (hy : y < K) (hd : d < R)
    (valid : K ≤ d → cap_valid (x*y) d cap root)
    (out : Option (Option Nat)) :
    runtime x y d cap root out ↔ out = Ratio.source x y d false := by
  have bound := Nat.mul_le_mul (show x ≤ R by omega) (show y ≤ K by omega)
  have product : x*y < 2^256 := by omega
  obtain ⟨small,large⟩ := Ratio.downcast d hd
  by_cases zero : d=0
  · simp [runtime,Ratio.source,guard,product,zero]; rfl
  have pos : 0 < d := by omega
  have original : Ratio.source x y d false =
      some (if x*y/d < R then some (x*y/d) else none) := by
    simp [Ratio.source,guard,product,zero]
  rw [original]
  simp only [runtime,ite_eq_right zero,small,large,Nat.mod_eq_of_lt (by omega : x*y < P)]
  by_cases below : d<K
  · simp [below,show ¬ K ≤ d by omega,low_checked _ _ _ hx hy pos below]
  · have above : K ≤ d := by omega
    have good := big_enough _ _ _ hx hy above
    simp [below,above,good,high_checked _ _ _ _ _ _ pos hd (valid above) good]

-- A backend-specific bound can be checked once at the maximum
-- operands, independently of all runtime division results.
def criteria (maximum cap : Nat) (root : Bool) : Prop :=
  cap*R < P ∧ if root then (R-1)*maximum < cap*cap else (R-1)*maximum/K < cap

theorem specializes (x y d maximum cap : Nat) (root : Bool)
    (hx : x < R) (hy : y ≤ maximum) (large : d ≥ K)
    (ok : criteria maximum cap root) : cap_valid (x*y) d cap root := by
  have h := Nat.mul_le_mul (show x ≤ R-1 by omega) hy
  obtain ⟨small,bound⟩ := ok
  refine ⟨small,?_⟩
  split at bound
  · rename_i t
    rw [ite_eq_left t]
    exact Nat.lt_of_le_of_lt h bound
  · rename_i f
    rw [ite_eq_right f]
    have enough := (Nat.div_lt_iff_lt_mul (by decide : 0 < K)).mp bound
    exact (Nat.div_lt_iff_lt_mul (by omega : 0 < d)).mpr
      (Nat.lt_of_le_of_lt h (Nat.lt_of_lt_of_le enough (Nat.mul_le_mul_left cap large)))

theorem universal (x y d : Nat) (hx : x < R) (hy : y < K) (large : d ≥ K) :
    cap_valid (x*y) d (2^96) true := by
  apply specializes _ _ _ (K-1) _ _ hx (by omega) large
  unfold criteria
  decide +kernel

#print axioms Weighted.specializes
#print axioms Weighted.universal
#print axioms Weighted.high_checked
#print axioms Weighted.low_checked
#print axioms Weighted.exact
end Weighted
