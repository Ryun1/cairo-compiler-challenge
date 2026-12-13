namespace Checked.Limbs
set_option maxRecDepth 8192
set_option maxHeartbeats 1500000

abbrev p : Nat := 2^251 + 17*2^192 + 1
abbrev w : Nat := 2^128
abbrev k : Nat := 2^64

-- A shifted RC check is always accompanied by the unshifted one.
theorem short (a d : Nat) (ha : a<w) (hd : d≤w) :
    (a+(w-d))%p<w ↔ a<d := by
  have hp : 2*w<p := by decide
  rw [Nat.mod_eq_of_lt (by omega)]
  omega

theorem split (v q r : Nat) (hq : q<w) (hr : r<w)
    (eq : v=(q*k+r)%p) : v=q*k+r := by
  have hp : w*k+w<p := by decide
  have := Nat.mul_le_mul_right k (Nat.le_of_lt hq)
  rwa [Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt (Nat.add_le_add this (Nat.le_of_lt hr)) hp)] at eq

-- The 9 RC cells following the two sign cells in u128 wide_mul.
-- The high limb is constrained by a field equality rather than RC.
def Witness (a b high low a₁ a₀ q r carry : Nat) :=
  (a₀+(w-k))%p<w ∧ a₀<w ∧ a₁<w ∧
  a=(a₁*k+a₀)%p ∧
  (r+(w-k))%p<w ∧ r<w ∧ q<w ∧
  (a₁*b)%p=(q*k+r)%p ∧
  (carry+(w-2*k))%p<w ∧ carry<w ∧ low<w ∧
  (a₀*b+r*k)%p=(carry*w+low)%p ∧
  high=(q+carry)%p

theorem combine (a b high low a₁ a₀ q r carry : Nat)
    (ha : a<w) (hb : b<w)
    (valid : Witness a b high low a₁ a₀ q r carry) :
    high = a*b/w ∧ low = a*b%w ∧
    a₁ = a/k ∧ a₀ = a%k ∧ q = a₁*b/k ∧ r = a₁*b%k ∧
    carry = (a₀*b+r*k)/w := by
  obtain ⟨a₀s,a₀w,a₁w,ea,rs,rw',qw,eq,cs,cw,lw,el,eh⟩ := valid
  have hk : k≤w := by decide
  have kw : k*k=w := by decide
  have cap : 2*k≤w := by decide
  have hp : 2*k*w+w<p := by decide
  have hr := (short r k rw' hk).mp rs
  have hc := (short carry (2*k) cw cap).mp cs
  have h₀ := (short a₀ k a₀w hk).mp a₀s
  have h : a=a₁*k+a₀ := split a a₁ a₀ a₁w a₀w ea
  have h₁ : a₁<k := by
    apply Nat.lt_of_not_ge
    intro hn
    have := Nat.mul_le_mul_right k hn
    omega
  have m₁ : a₁*b≤k*w := Nat.mul_le_mul (Nat.le_of_lt h₁) (Nat.le_of_lt hb)
  have m₀ : a₀*b≤k*w := Nat.mul_le_mul (Nat.le_of_lt h₀) (Nat.le_of_lt hb)
  have rk : r*k≤k*k := Nat.mul_le_mul_right k (Nat.le_of_lt hr)
  have c : carry*w≤2*k*w := Nat.mul_le_mul_right w (Nat.le_of_lt hc)
  have big : k*w+w<p := by decide
  have small : 2*w<p := by decide
  rw [Nat.mod_eq_of_lt (show a₁*b<p by omega)] at eq
  have second := split (a₁*b) q r qw rw' eq
  rw [Nat.mod_eq_of_lt (show a₀*b+r*k<p by omega),
      Nat.mod_eq_of_lt (Nat.lt_of_le_of_lt (Nat.add_le_add c (Nat.le_of_lt lw)) hp)] at el
  rw [Nat.mod_eq_of_lt (show q+carry<p by omega)] at eh
  have tall : a*b=high*w+low := by
    rw [h,eh,Nat.add_mul, Nat.mul_right_comm a₁ k b,second, Nat.add_mul,
        Nat.mul_assoc q k k,kw, Nat.add_mul]
    omega
  have decomp (x y z base : Nat) (pos : 0<base) (bound : z<base)
      (e : x=y*base+z) : y=x/base ∧ z=x%base := by
    obtain ⟨d,m⟩ := (Nat.div_mod_unique pos).mpr
      (show z+base*y=x ∧ z<base by rw [Nat.add_comm,Nat.mul_comm]; exact ⟨e.symm,bound⟩)
    exact ⟨d.symm,m.symm⟩
  obtain ⟨x,y⟩ := decomp _ _ _ _ (by decide) lw tall
  obtain ⟨s,t⟩ := decomp _ _ _ _ (by decide) h₀ h
  obtain ⟨u,v⟩ := decomp _ _ _ _ (by decide) hr second
  exact ⟨x,y,s,t,u,v,(decomp _ _ _ _ (by decide) lw el).1⟩

#print axioms combine
end Checked.Limbs

namespace Checked.Limbs
open Checked.Signed

-- Both the sign test and final magnitude test choose a W-sized window.
-- An arbitrary nonzero hint selects the upper field representation.
def Window (v flag : Int) :=
  if flag ≠ 0 then enc (v+W)<W else enc v<W

theorem window (v flag : Int) (range : -W ≤ v ∧ v<W) :
    (Window v flag ↔ (flag ≠ 0 ↔ v<0)) ∧ (W ≤ enc v ↔ v<0) := by
  have scale : 0<W ∧ 4*W<P := by decide
  unfold Window
  rw [small v (by omega),small (v+W) (by omega)]
  by_cases b : flag=0 <;> simp [b] <;> split <;> (try split) <;> omega

theorem magnitude (v flag limit : Int) (hv : 0 ≤ v ∧ v<W) (hl : 0<limit ∧ limit≤W) :
    Window (v-limit) flag ↔ (flag ≠ 0 ↔ v<limit) := by
  rw [(window (v-limit) flag (by omega)).1]
  omega

#print axioms window
#print axioms magnitude
end Checked.Limbs

-- Complement the success theorem for controls and retained fallible products.
theorem Checked.Limbs.overflow (x y : Int) :
    Signed.signedMagnitude x y = none ↔ ¬Signed.inside Signed.full (x*y) := by
  by_cases fit : Signed.inside Signed.full (x*y)
  · simp [Signed.fitsMagnitude x y fit, fit]
  rw [iff_true_intro fit]
  simp only [Signed.inside] at fit
  simp only [Signed.signedMagnitude,← Int.natAbs_mul]
  by_cases hi : (x*y).natAbs / 2^128 = 0
  · have bound := (Nat.div_eq_zero_iff_lt (by decide : 0<2^128)).mp hi
    simp only [hi,Nat.mod_eq_of_lt bound,bne_self_eq_false,Bool.false_eq_true,ite_false]
    by_cases a : x<0 <;> by_cases b : y<0
    · have := Int.mul_nonneg_of_nonpos_of_nonpos (by omega : x≤0) (by omega : y≤0)
      simp [a,b] <;> omega
    · have := Int.mul_nonpos_of_nonpos_of_nonneg (by omega : x≤0) (by omega : 0≤y)
      simp [a,b] <;> omega
    · have := Int.mul_nonpos_of_nonneg_of_nonpos (by omega : 0≤x) (by omega : y≤0)
      simp [a,b] <;> omega
    · have := Int.mul_nonneg (by omega : 0≤x) (by omega : 0≤y)
      simp [a,b] <;> omega
  · simp [hi]

#print axioms Checked.Limbs.overflow

namespace Checked.Limbs
-- No typed input loses its only valid witness. Construct the four internal
-- quotient/remainders plus carry and use uniqueness to recover the output.
theorem complete (a b : Nat) (ha : a<w) (hb : b<w) :
    Witness a b (a*b/w) (a*b%w) (a/k) (a%k) ((a/k)*b/k) ((a/k)*b%k)
      (((a%k)*b+((a/k)*b%k)*k)/w) := by
  have kw : k*k=w := by decide
  have le : k≤w := by decide
  have kp : 0<k := by decide
  have wp : 0<w := by decide
  let x := a/k
  let y := a%k
  let q := x*b/k
  let r := x*b%k
  let total := y*b+r*k
  let carry := total/w
  let low := total%w
  let high := (q+carry)%p
  have xk : x<k := (Nat.div_lt_iff_lt_mul kp).mpr (by rw [kw]; exact ha)
  have yk : y<k := Nat.mod_lt _ kp
  have rk : r<k := Nat.mod_lt _ kp
  have qw : q<w := by
    apply (Nat.div_lt_iff_lt_mul kp).mpr
    rw [Nat.mul_comm w]
    exact Nat.mul_lt_mul_of_lt_of_le xk (Nat.le_of_lt hb) wp
  have c₂ : carry<2*k := by
    apply (Nat.div_lt_iff_lt_mul wp).mpr
    have m : y*b < k*w := Nat.mul_lt_mul_of_lt_of_le yk (Nat.le_of_lt hb) wp
    have t : r*k ≤ k*k := Nat.mul_le_mul_right _ (Nat.le_of_lt rk)
    have big : w≤k*w := Nat.le_mul_of_pos_left w kp
    rw [Nat.mul_assoc]
    unfold total
    omega
  have cw : carry<w := Nat.lt_of_lt_of_le c₂ (by decide)
  have decomposition (v z : Nat) : v/z*z+v%z=v := by
    rw [Nat.mul_comm]
    exact Nat.div_add_mod v z
  have ok : Witness a b high low x y q r carry := by
    refine ⟨(short _ _ (by omega : y<w) le).mpr yk,by omega,by omega,?_,
            (short _ _ (by omega : r<w) le).mpr rk,by omega,qw,?_,
            (short _ _ cw (by decide)).mpr c₂,cw,Nat.mod_lt _ wp,?_,rfl⟩
    · unfold x y
      rw [decomposition, Nat.mod_eq_of_lt (Nat.lt_trans ha (by decide : w<p))]
    · unfold q r
      rw [decomposition]
    · unfold carry low
      rw [decomposition]
  obtain ⟨hi,lo,_⟩ := combine _ _ _ _ _ _ _ _ _ ha hb ok
  rwa [hi,lo] at ok

#print axioms complete
end Checked.Limbs
