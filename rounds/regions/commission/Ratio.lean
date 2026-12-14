import Std

namespace Ratio
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "M" => (2^256 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

structure Inputs (x y d : Nat) : Prop where
  amount : x < R
  rate : y < K
  nonzero : 1 < d
  small : d < 2^58

-- Three range checks, a comparison witness and the field identity
-- from KnownSmallRhs. No assumption that the DivMod hint is honest.
def constraints (a d q r : Nat) : Prop :=
  r < R ∧ (∃ c, c < R ∧ (r + 1 + c) % P = d) ∧
  q < R ∧ (d*q + r) % P = a

theorem checked (a d q r : Nat) (hd : 0 < d) (small : d < 2^122)
    (fits : a / d < R) :
    constraints a d q r ↔ q = a / d ∧ r = a % d := by
  have safe (x y : Nat) (hx : x < R) (hy : y < R) : d * x + y < P := by
    have bound := Nat.mul_le_mul (show d ≤ 2^122 by omega) (show x ≤ R by omega)
    omega
  constructor
  · rintro ⟨hr, ⟨c,hc,h⟩, hq, value⟩
    rw [Nat.mod_eq_of_lt (by omega)] at h
    rw [Nat.mod_eq_of_lt (safe _ _ hq hr)] at value
    have rem : r < d := by omega
    rw [←value, Nat.add_comm (d*q), Nat.add_mul_div_left _ _ hd,
        Nat.div_eq_of_lt rem, Nat.zero_add, Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt rem]
    exact ⟨rfl,rfl⟩
  · rintro ⟨rfl,rfl⟩
    have rem := Nat.mod_lt a hd
    refine ⟨by omega, ⟨d - (a%d + 1), by omega, ?_⟩, fits, ?_⟩
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_of_lt (safe _ _ fits (by omega)), Nat.div_add_mod]

-- The success arm proves h < K. Its complementary arm proves h ≥ K.
-- The modular subtraction on failure cannot alias a smaller value.
theorem downcast (h : Nat) (bound : h < R) :
    ((h + (R-K)) % P < R ↔ h < K) ∧
    ((h + (P-K)) % P < R ↔ K ≤ h) := by
  constructor
  · rw [Nat.mod_eq_of_lt (by omega)]; omega
  · by_cases small : h < K
    · rw [Nat.mod_eq_of_lt (by omega)]; omega
    · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]; omega

def numerator (x y d : Nat) (up : Bool) := x*y + if up then d-1 else 0

-- Source checks the original CeilDiv additions and subtraction before
-- returning its fallible u128 cast. All calculations use naturals.
def source (x y d : Nat) (up : Bool) : Option (Option Nat) := do
  guard (x*y < M)
  guard (d ≠ 0)
  let p ← if up then do
      guard (x*y+d < M)
      guard (0 < x*y+d)
      pure (x*y+d-1)
    else pure (x*y)
  pure (if p/d < R then some (p/d) else none)

variable {x y d : Nat}

theorem bound (ok : Inputs x y d) : x*y+d < R*K := by
  have h := Nat.mul_le_mul (show x ≤ R-1 by have := ok.amount; omega)
    (show y ≤ K-1 by have := ok.rate; omega)
  have := ok.small
  omega

theorem specification (ok : Inputs x y d) (up : Bool) :
    numerator x y d up < R*K ∧
    source x y d up =
      some (if numerator x y d up / d < R then some (numerator x y d up / d) else none) := by
  have h := bound ok
  have nz := ok.nonzero
  have product : x*y < M := by omega
  have positive : d ≠ 0 := by omega
  have added : x*y+d < M := by omega
  have lower : 0 < x*y+d := by omega
  have shift : x*y+d-1 = x*y+(d-1) := by omega
  constructor
  · unfold numerator; split <;> omega
  · cases up <;> simp [source, numerator, product, positive, added, lower, shift, guard]

theorem decompose (a d : Nat) (hd : 0 < d) :
    a/d = a/(d*K)*K + a%(d*K)/d ∧ a%(d*K)/d < K := by
  have pos : 0 < d*K := Nat.mul_pos hd (by decide)
  constructor
  · have eq := Nat.mod_add_div a (d*K)
    rw [Nat.mul_assoc] at eq
    calc
      a/d = (a%(d*K) + d*(K*(a/(d*K)))) / d := by rw [eq]
      _ = a/(d*K)*K + a%(d*K)/d := by
        rw [Nat.add_mul_div_left _ _ hd, Nat.mul_comm K, Nat.add_comm]
  · exact (Nat.div_lt_iff_lt_mul hd).2 (by rw [Nat.mul_comm K d]; exact Nat.mod_lt _ pos)

def two (a d : Nat) (out : Option Nat) : Prop :=
  ∃ h r, constraints a (d*K) h r ∧
    (((h+(P-K))%P < R ∧ out = none) ∨
     ((h+(R-K))%P < R ∧ ∃ lo rem, constraints r d lo rem ∧ out = some (h*K+lo)))

theorem fused (ok : Inputs x y d) (up : Bool) (out : Option Nat) :
    two (numerator x y d up) d out ↔ source x y d up = some out := by
  obtain ⟨small, original⟩ := specification ok up
  rw [original]
  generalize numerator x y d up = a at *
  have positive := ok.nonzero
  have smallD := ok.small
  have hd : 0 < d := by omega
  have pos : 0 < d*K := Nat.mul_pos hd (by decide)
  have coarse : a/(d*K) < R := (Nat.div_lt_iff_lt_mul pos).2 (by omega)
  obtain ⟨eq, rem⟩ := decompose a d hd
  have nonnegative : 0 ≤ a%(d*K)/d := Nat.zero_le _
  have fits : a/d < R ↔ a/(d*K) < K := by omega
  have low : a%(d*K)/d < R := by omega
  obtain ⟨success, failure⟩ := downcast _ coarse
  constructor
  · rintro ⟨h,r,hs,tail⟩
    obtain ⟨rfl,rfl⟩ := (checked _ _ _ _ pos (by omega) coarse).mp hs
    rcases tail with ⟨bad,rfl⟩ | ⟨good,lo,residue,proof,rfl⟩
    · have := failure.mp bad
      rw [ite_eq_right (by omega)]
    · have := success.mp good
      obtain ⟨rfl,rfl⟩ := (checked _ _ _ _ hd (by omega) low).mp proof
      rw [ite_eq_left (by omega), eq]
  · intro e
    refine ⟨_,_,(checked _ _ _ _ pos (by omega) coarse).mpr ⟨rfl,rfl⟩,?_⟩
    split at e
    · rename_i good
      right
      exact ⟨success.mpr (fits.mp good),_,_,(checked _ _ _ _ hd (by omega) low).mpr ⟨rfl,rfl⟩,
             by rw [←eq]; exact (Option.some.inj e).symm⟩
    · exact Or.inl ⟨failure.mpr (by omega),(Option.some.inj e).symm⟩

theorem single (ok : Inputs x y d) (up : Bool) (q : Nat)
    (fits : numerator x y d up / d < R) :
    (∃ r, constraints (numerator x y d up) d q r) ↔ source x y d up = some (some q) := by
  have hd := ok.nonzero
  have small := ok.small
  rw [(specification ok up).2, ite_eq_left fits]
  simp only [checked _ _ _ _ (show 0 < d by omega) (show d < 2^122 by omega) fits,
             Option.some.injEq]
  constructor
  · rintro ⟨_,h,_⟩; exact h.symm
  · intro h; exact ⟨_,h.symm,rfl⟩

#print axioms Ratio.checked
#print axioms Ratio.downcast
#print axioms Ratio.specification
#print axioms Ratio.fused
#print axioms Ratio.single
end Ratio
