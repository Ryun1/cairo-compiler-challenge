import Terms214

namespace DigitImage
open Settle Dynamic
local notation "P" => (2^251+17*2^192+1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "C" => (2^96 : Nat)

-- Following the base-2^64 argument of regions/fullratio/Digits.
-- All equalities here are over naturals, including x*y when x*y≥P.
def mid (x y : Nat) := (x%K)*y
def hi (x y : Nat) := (x/K)*y + mid x y/K
def lo (x y : Nat) := mid x y%K
def rem (x y d : Nat) := hi x y%d*K + lo x y

theorem rebuild (x y : Nat) : hi x y*K+lo x y = x*y := by
  unfold hi lo mid
  rw [Nat.add_mul,Nat.add_assoc,Nat.mul_comm (_/K) K,Nat.add_comm (K*(_/K)),
      Nat.mod_add_div,Nat.mul_comm (_*y),←Nat.mul_assoc,←Nat.add_mul,
      Nat.add_comm,Nat.mod_add_div]

theorem assemble (x y d : Nat) (pos : 0<d) :
    hi x y/d*K + rem x y d/d=x*y/d := by
  have dec : x*y=rem x y d+d*(hi x y/d*K) := by
    unfold rem
    rw [←Nat.mul_assoc,Nat.add_right_comm (_*K),←Nat.add_mul,Nat.mod_add_div,rebuild]
  rw [dec,Nat.add_mul_div_left _ _ pos,Nat.add_comm]

theorem digits (x y d : Nat) (hx : x<R) (hy : y<R) :
    x/K<R ∧ mid x y<K*R ∧ hi x y<K*R ∧ lo x y<K ∧
    At (args x y d) fragment (mid x y) ∧ At (args x y d) upper (hi x y) ∧
    At (args x y d) lower (lo x y) := by
  have fit := Nat.mod_lt x (by decide : 0<K)
  have size := Nat.mul_le_mul (show x%K≤K-1 by omega) (show y≤R-1 by omega)
  have sub : mid x y<K*R := by unfold mid; omega
  have a := Nat.mul_le_mul (show x/K≤K-1 by omega) (show y≤R-1 by omega)
  have whole : hi x y<K*R := by unfold hi; omega
  have m : At (args x y d) fragment (mid x y) := by
    intro h l
    unfold fragment
    rw [Term.val,Term.val,Term.val,Term.val,Term.val]
    exact Nat.mod_eq_of_lt (show mid x y<P by omega)
  refine ⟨by omega,sub,whole,Nat.mod_lt _ (by decide),m,?_,?_⟩
  · intro h l
    unfold upper
    rw [Term.val,Term.val,Term.val,Term.val,Term.val,Term.val,
        Term.val,m,Term.val,Nat.mod_add_mod]
    exact Nat.mod_eq_of_lt (show hi x y<P by omega)
  · intro h l
    unfold lower
    rw [Term.val,m,Term.val]
    rfl

theorem fail_early (x y d : Nat) (pos : 0<d) (small : d<K) (bad : R≤hi x y) :
    R≤x*y/d := by
  apply (Nat.le_div_iff_mul_le pos).mpr
  have eq := rebuild x y
  omega

def plan (d : Nat) : Plan := if d<K then .small else .split C

theorem usable (n d : Nat) (pos : 0<d) (hd : d<R)
    (big : n<K*R) (short : d<K → n<R) :
    Weight.Valid (plan d) n d := by
  unfold plan
  by_cases small : d<K
  · rw [ite_eq_left small]
    exact Weight.small_plan _ _ pos small (short small)
  rw [ite_eq_right small]
  have fits : n/d<R := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  exact ⟨pos,by omega,show C*R<P by decide +kernel,show n<C*C by omega,fits⟩

theorem actual (x y d : Nat) (pos : 0<d) (hd : d<R)
    (ha : hi x y<K*R) (hb : lo x y<K)
    (a : At (args x y d) upper (hi x y)) (b : At (args x y d) lower (lo x y))
    (short : d<K → hi x y<R) :
    Weight.Valid (plan d) (hi x y) d ∧ Weight.Valid (plan d) (rem x y d) d ∧
    x*y/d<R*K ∧ At (args x y d) second (rem x y d) ∧
    At (args x y d) joined (x*y/d) := by
  have tail := Nat.mod_lt (hi x y) pos
  have ht : rem x y d<K*R := by unfold rem; omega
  have u := usable _ _ pos hd ha short
  have v := usable _ _ pos hd ht (by unfold rem; omega)
  have z : x*y/d<R*K := by
    rw [←rebuild]
    by_cases small : d<K
    · have := short small
      exact Nat.lt_of_le_of_lt (Nat.div_le_self _ _) (by omega)
    · exact (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have tx : At (args x y d) second (rem x y d) := by
    intro h l
    unfold second
    simp only [Term.val,show ∀ h l,upper.val (args x y d) h l=hi x y from a,show ∀ h l,lower.val (args x y d) h l=lo x y from b,Nat.mod_add_mod]
    exact Nat.mod_eq_of_lt (show rem x y d<P by omega)
  refine ⟨u,v,z,tx,?_⟩
  intro h l
  unfold joined
  simp only [Term.val,show ∀ h l,upper.val (args x y d) h l=hi x y from a,show ∀ h l,second.val (args x y d) h l=rem x y d from tx,Nat.mod_add_mod]
  change (hi x y/d*K+rem x y d/d)%P=x*y/d
  rw [assemble _ _ _ pos,Nat.mod_eq_of_lt (by omega)]

#print axioms actual
#print axioms fail_early
end DigitImage
