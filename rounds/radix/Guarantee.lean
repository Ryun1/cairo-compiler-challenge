-- Appended to Arithmetic.lean and Product.lean.
namespace Checked.Guarantee

-- The three groups of three range checks and the field equalities in
-- build_u128_mul_guarantee_verify. The divmod hints choose witnesses
-- only. No hypothesis states that their values are correct.
def fixed (x limit : Nat) : Prop :=
  x < 2^128 ∧ (x + (2^128 - limit)) % prime < 2^128

def split (x q r : Nat) : Prop :=
  fixed r (2^64) ∧ q < 2^128 ∧ x = ((q * 2^64) % prime + r) % prime

def accepts (x y hi lo : Nat) : Prop :=
  ∃ x1 x0 upper digit carry : Nat,
    split x x1 x0 ∧ split ((x1 * y) % prime) upper digit ∧
    fixed carry (2^65) ∧ lo < 2^128 ∧
    ((x0 * y) % prime + (digit * 2^64) % prime) % prime =
      ((carry * 2^128) % prime + lo) % prime ∧
    hi = (upper + carry) % prime

theorem fixed_iff (x n : Nat) (hn : n ≤ 2^128) : fixed x n ↔ x < n := by
  have hp : 2^194 < prime := by decide
  unfold fixed
  constructor
  · rintro ⟨hx,h⟩
    rw [Nat.mod_eq_of_lt (by omega)] at h
    omega
  · intro h
    rw [Nat.mod_eq_of_lt (by omega)]
    omega

theorem split_iff (x q r : Nat) :
    split x q r ↔ r < 2^64 ∧ q < 2^128 ∧ x = q * 2^64 + r := by
  have hp : 2^194 < prime := by decide
  unfold split
  rw [fixed_iff _ _ (by decide)]
  constructor <;> rintro ⟨hr,hq,h⟩ <;> refine ⟨hr,hq,?_⟩
  · rw [Nat.mod_eq_of_lt (by omega : q * 2^64 < prime), Nat.mod_eq_of_lt (by omega)] at h
    exact h
  · rw [Nat.mod_eq_of_lt (by omega : q * 2^64 < prime), Nat.mod_eq_of_lt (by omega)]
    exact h

theorem limbs (x y q r : Nat) (small : x*y < 2^128)
    (eq : x = q * 2^64 + r) :
    q*y < 2^64 ∧ r*y < 2^128 ∧ x*y = r*y + q*y*2^64 := by
  have h := congrArg (fun z => z * y) eq
  change x*y = (q * 2^64 + r)*y at h
  rw [Nat.add_mul, Nat.mul_right_comm q] at h
  omega

theorem eliminate (x y hi lo : Nat) (hx : x < 2^128) (small : x*y < 2^128) :
    accepts x y hi lo ↔ hi = 0 ∧ lo = (x*y) % prime := by
  have hp : 2^194 < prime := by decide
  rw [Nat.mod_eq_of_lt (by omega : x*y < prime)]
  constructor
  · rintro ⟨q,r,u,d,c,s,t,carry,hlo,eq,last⟩
    obtain ⟨_,_,xeq⟩ := (split_iff ..).mp s
    obtain ⟨h1,h0,hxy⟩ := limbs x y q r small xeq
    rw [Nat.mod_eq_of_lt (by omega : q*y < prime), split_iff] at t
    rw [fixed_iff _ _ (by decide)] at carry
    rw [Nat.mod_eq_of_lt (by omega : r*y < prime),
        Nat.mod_eq_of_lt (by omega : d*2^64 < prime),
        Nat.mod_eq_of_lt (by omega : r*y + d*2^64 < prime),
        Nat.mod_eq_of_lt (by omega : c*2^128 < prime),
        Nat.mod_eq_of_lt (by omega)] at eq
    rw [Nat.mod_eq_of_lt (by omega)] at last
    omega
  · rintro ⟨rfl,rfl⟩
    let q := x / 2^64
    let r := x % 2^64
    have xe : x = q * 2^64 + r := by
      rw [Nat.mul_comm, Nat.add_comm]
      exact (Nat.mod_add_div x _).symm
    obtain ⟨h1,h0,hxy⟩ := limbs x y q r small xe
    refine ⟨q,r,0,q*y,0,?_,?_,?_,small,?_,rfl⟩
    · rw [split_iff]
      exact ⟨Nat.mod_lt _ (by decide),by omega,xe⟩
    · rw [split_iff,Nat.mod_eq_of_lt (by omega)]
      exact ⟨h1,by decide, by simp⟩
    · unfold fixed; decide +kernel
    · rw [Nat.mod_eq_of_lt (by omega : r*y < prime),
          Nat.mod_eq_of_lt (by omega : q*y*2^64 < prime), ← hxy]
      simp

-- The rewritten result can be consumed by any continuation observing
-- both limbs. Interval evidence uses the same endpoint checks as Mul.
theorem certified (a b out : Bounds) (x y : Nat)
    (hx : inRange x a) (hy : inRange y b) (width : a.hi < 2^128)
    (lower : exactProduct a.lo b.lo out.lo)
    (upper : exactProduct a.hi b.hi out.hi) (fits : out.hi < 2^128)
    (k : Nat → Nat → α) (result : α) :
    inRange ((x*y)%prime) out ∧
    ((∃ hi lo, accepts x y hi lo ∧ k hi lo = result) ↔ k 0 ((x*y)%prime) = result) := by
  have ok := product_correct a b out x y out.hi hx hy lower upper (Nat.le_refl _) fits
  have bound := Nat.mul_le_mul hx.2 hy.2
  rw [← (exact_iff ..).mp upper] at bound
  have eq := fun hi lo => eliminate x y hi lo (Nat.lt_of_le_of_lt hx.2 width)
    (Nat.lt_of_le_of_lt bound fits)
  refine ⟨ok.2,?_⟩
  constructor
  · rintro ⟨hi,lo,h,r⟩
    obtain ⟨rfl,rfl⟩ := (eq hi lo).mp h
    exact r
  · intro r
    exact ⟨_,_,(eq _ _).mpr ⟨rfl,rfl⟩,r⟩

example : (2^64-1)*(2^64+1) = (2^128-1 : Nat) := by decide +kernel
example : (2^64-1)*(2^64+2) ≥ (2^128 : Nat) := by decide +kernel

#print axioms eliminate
#print axioms certified
end Checked.Guarantee
