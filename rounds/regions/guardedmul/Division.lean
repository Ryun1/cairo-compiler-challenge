-- Full-width guarantee and division arithmetic, including dishonest hints.
namespace Guarded
open Checked Checked.Guarantee
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251+17*2^192+1 : Nat)

theorem digit (x y : Nat) (hx : x<K) (hy : y<R) : x*y<K*R :=
  Nat.lt_of_le_of_lt (Nat.mul_le_mul (show x≤K-1 by omega) (show y≤R-1 by omega)) (by decide)

theorem rebuild (x y q r u d : Nat) (h : x=q*K+r) (t : q*y=u*K+d) :
    x*y = R*u + r*y + d*K := by
  rw [h,Nat.add_mul,Nat.mul_right_comm q,t,Nat.add_mul]
  omega

theorem product (x y hi lo : Nat) (hx : x<R) (hy : y<R) :
    accepts x y hi lo ↔ hi=x*y/R ∧ lo=x*y%R := by
  have hp : 2^194 < prime := by decide
  have bounds := Nat.mul_le_mul (show x≤R-1 by omega) (show y≤R-1 by omega)
  constructor
  · rintro ⟨q,r,u,d,c,s,t,carry,hlo,eq,last⟩
    obtain ⟨hr,_,xeq⟩ := (split_iff ..).mp s
    have upper := digit q y (by omega) hy
    have lower := digit r y hr hy
    rw [Nat.mod_eq_of_lt (by omega : q*y < prime), split_iff] at t
    obtain ⟨hd,_,teq⟩ := t
    have original := rebuild x y q r u d xeq teq
    rw [fixed_iff _ _ (by decide)] at carry
    rw [Nat.mod_eq_of_lt (by omega : r*y < prime),
        Nat.mod_eq_of_lt (by omega : d*K < prime),
        Nat.mod_eq_of_lt (by omega : r*y+d*K < prime),
        Nat.mod_eq_of_lt (by omega : c*R < prime),
        Nat.mod_eq_of_lt (by omega)] at eq
    rw [Nat.mod_eq_of_lt (by omega)] at last
    omega
  · rintro ⟨rfl,rfl⟩
    let q := x/K
    let r := x%K
    let u := q*y/K
    let d := q*y%K
    let c := (r*y+d*K)/R
    have hq : q<K := by unfold q; omega
    have hr : r<K := Nat.mod_lt _ (by decide)
    have hd : d<K := Nat.mod_lt _ (by decide)
    have upper := digit q y hq hy
    have lower := digit r y hr hy
    have hu : u<R := by unfold u;omega
    have hc : c<2^65 := by unfold c;omega
    have sx : x=q*K+r := by unfold q r; omega
    have sy : q*y=u*K+d := by unfold u d; omega
    have original := rebuild x y q r u d sx sy
    refine ⟨q,r,u,d,c,(split_iff ..).mpr ⟨hr,by omega,sx⟩,?_,
            (fixed_iff _ _ (by decide)).mpr hc,Nat.mod_lt _ (by decide),?_,?_⟩
    · rw [Nat.mod_eq_of_lt (by omega : q*y < prime),split_iff]
      exact ⟨hd, hu, sy⟩
    · rw [Nat.mod_eq_of_lt (by omega : r*y < prime),
          Nat.mod_eq_of_lt (by omega : d*K < prime),
          Nat.mod_eq_of_lt (by omega : r*y+d*K < prime),
          Nat.mod_eq_of_lt (by omega : c*R < prime),Nat.mod_eq_of_lt (by omega)]
      unfold c
      omega
    · rw [Nat.mod_eq_of_lt (by omega)]
      unfold c
      omega

def pair (x y : Nat) := x+R*y

def residue (r s d e : Nat) : Prop :=
  if (e+P-s)%P=0 then (d+P-r-1)%P < R else (e+P-s)%P < R

theorem ordered (r s d e : Nat) (hr : r<R) (hs : s<R) (hd : d<R) (he : e<R) :
    residue r s d e ↔ pair r s < pair d e := by
  unfold residue pair
  by_cases top : s≤e
  · rw [Nat.mod_eq_sub_mod (by omega : P≤e+P-s),Nat.mod_eq_of_lt (by omega)]
    split
    · by_cases low : r<d
      · rw [Nat.mod_eq_sub_mod (by omega : P≤d+P-r-1),Nat.mod_eq_of_lt (by omega)]
        omega
      · rw [Nat.mod_eq_of_lt (by omega)]
        omega
    · omega
  · rw [Nat.mod_eq_of_lt (by omega : e+P-s < P)]
    split <;> omega

def cross (q z d e t : Nat) : Prop :=
  let a := if z=0 then q else z
  let b := if z=0 then e else d
  (z=0 ∨ e=0) ∧ ∃ small large,
    ((small=a ∧ large=b) ∨ (small=b ∧ large=a)) ∧
    (small+(R-K))%P < R ∧ t=(small*large)%P

theorem scaled (a b t : Nat) (ha : a<R) (hb : b<R) :
    (∃ s l, ((s=a ∧ l=b) ∨ (s=b ∧ l=a)) ∧ (s+(R-K))%P < R ∧ t=(s*l)%P)
      ↔ (a<K ∨ b<K) ∧ t=a*b := by
  constructor
  · rintro ⟨s,l,h,small,eq⟩
    have left : s<R := by omega
    have right : l<R := by omega
    rw [Nat.mod_eq_of_lt (by omega)] at small
    have sl : s<K := by omega
    have safe := digit s l sl right
    rw [Nat.mod_eq_of_lt (by omega)] at eq
    refine ⟨by omega,?_⟩
    rcases h with ⟨rfl,rfl⟩|⟨rfl,rfl⟩
    · exact eq
    · exact eq.trans (Nat.mul_comm _ _)
  · rintro ⟨left|right,rfl⟩
    · refine ⟨a,b,Or.inl ⟨rfl,rfl⟩,?_,?_⟩
      · rw [Nat.mod_eq_of_lt (by omega)]; omega
      · have := digit _ _ left hb
        exact (Nat.mod_eq_of_lt (by omega)).symm
    · refine ⟨b,a,Or.inr ⟨rfl,rfl⟩,?_,?_⟩
      · rw [Nat.mod_eq_of_lt (by omega)]; omega
      · have := digit _ _ right ha
        rw [Nat.mod_eq_of_lt (by omega),Nat.mul_comm]

theorem cross_checked (q z d e t : Nat) (hq : q<R) (hz : z<R) (hd : d<R) (he : e<R)
    (witness : cross q z d e t) : z*e=0 ∧ t=q*e+z*d ∧ t<K*R := by
  unfold cross at witness
  by_cases h : z=0
  · subst z
    simp only [ite_true,true_or,true_and,Nat.zero_mul,Nat.add_zero] at *
    obtain ⟨u,eq⟩ := (scaled q e t hq he).mp witness
    refine ⟨eq,?_⟩
    rw [eq]
    rcases u with h|h
    · exact digit q e h he
    · rw [Nat.mul_comm];exact digit e q h hq
  · obtain ⟨whereZero,witness⟩ := witness
    have empty := whereZero.resolve_left h
    subst e
    simp only [ite_eq_right h,Nat.mul_zero,Nat.zero_add,true_and] at *
    obtain ⟨u,eq⟩ := (scaled z d t hz hd).mp witness
    refine ⟨eq,?_⟩
    rw [eq]
    rcases u with h|h
    · exact digit z d h hd
    · rw [Nat.mul_comm];exact digit d z h hz

theorem one_small (a b : Nat) (lt : a*b<R) : a<K ∨ b<K := by
  by_cases low : a<K
  · exact Or.inl low
  · right
    apply Nat.lt_of_not_ge
    intro high
    have impossible : K*K≤a*b := Nat.mul_le_mul (show K≤a by omega) high
    omega

theorem cross_exists (q z d e : Nat) (hq : q<R) (hz : z<R) (hd : d<R) (he : e<R)
    (top : z*e=0) (t : q*e+z*d<R) : cross q z d e (q*e+z*d) := by
  have zero := Nat.mul_eq_zero.mp top
  unfold cross
  refine ⟨zero,?_⟩
  by_cases h : z=0
  · subst z
    simp only [ite_true,Nat.zero_mul,Nat.add_zero] at *
    exact (scaled _ _ _ hq he).mpr ⟨one_small q e t,rfl⟩
  · have empty := zero.resolve_left h
    subst e
    simp only [ite_eq_right h,Nat.mul_zero,Nat.zero_add] at *
    exact (scaled _ _ _ hz hd).mpr ⟨one_small z d t,rfl⟩

-- The low subtraction and field division are written in equivalent
-- multiplicative form. The bit equation remains an arbitrary witness
-- check. The high product is checked by a consumed guarantee.
def raw (a b d e q z r s : Nat) : Prop :=
  q<R ∧ z<R ∧ r<R ∧ s<R ∧ residue r s d e ∧
  ∃ hi lo carry t, accepts q d hi lo ∧ carry<P ∧ carry*carry%P=carry ∧
    (lo+r)%P=(a+R*carry)%P ∧ cross q z d e t ∧ b=(carry+hi+s+t)%P

theorem expand (q z d e : Nat) :
    pair q z * pair d e = q*d+R*(q*e+z*d+R*(z*e)) := by
  unfold pair
  simp only [Nat.add_mul,Nat.mul_add]
  ac_rfl

theorem bound (a b : Nat) (ha : a<R) (hb : b<R) : pair a b < R*R := by
  unfold pair
  omega

set_option maxHeartbeats 900000 in
theorem division (a b d e q z r s : Nat) (ha : a<R) (hb : b<R) (hd : d<R) (he : e<R) :
    raw a b d e q z r s ↔ q<R ∧ z<R ∧ r<R ∧ s<R ∧
      pair a b=pair q z*pair d e+pair r s ∧ pair r s<pair d e := by
  constructor
  · rintro ⟨hq,hz,hr,hs,rem,hi,lo,c,t,mul,small,bit,low,witness,high⟩
    refine ⟨hq,hz,hr,hs,?_,(ordered _ _ _ _ hr hs hd he).mp rem⟩
    obtain ⟨rfl,rfl⟩ := (product _ _ _ _ hq hd).mp mul
    have inside : q*d < R*R :=
      Nat.lt_of_le_of_lt (Nat.mul_le_mul (show q≤R-1 by omega) (show d≤R-1 by omega)) (by decide)
    have hc : c≤1 := by have := CairoPrime.bit c small bit; omega
    obtain ⟨top,val,lim⟩ := cross_checked _ _ _ _ _ hq hz hd he witness
    rw [Nat.mod_eq_of_lt (by omega : q*d%R+r<P),Nat.mod_eq_of_lt (by omega : a+R*c<P)] at low
    rw [Nat.mod_eq_of_lt (by omega)] at high
    rw [expand,top]
    unfold pair
    omega
  · rintro ⟨hq,hz,hr,hs,equal,lower⟩
    refine ⟨hq,hz,hr,hs,(ordered _ _ _ _ hr hs hd he).mpr lower,?_⟩
    let lo := q*d%R
    let hi := q*d/R
    let carry := (lo+r)/R
    let t := q*e+z*d
    rw [expand] at equal
    unfold pair at equal
    have top : z*e=0 := by omega
    have tt : t<R := by unfold t;omega
    have ct : carry≤1 := by unfold carry lo;omega
    have h : lo+r=a+R*carry := by unfold carry lo; omega
    have j : b=carry+hi+s+t := by unfold carry lo hi t; omega
    refine ⟨hi,lo,carry,t,(product _ _ _ _ hq hd).mpr ⟨rfl,rfl⟩,by omega,?_,?_,
        cross_exists _ _ _ _ hq hz hd he top tt,?_⟩
    · have : carry=0 ∨ carry=1 := by omega
      rcases this with val|val <;> rw [val] <;> decide
    · rw [h]
    · rw [←j,Nat.mod_eq_of_lt (by omega)]

theorem checked (a b d e q z r s : Nat) (ha : a<R) (hb : b<R) (hd : d<R) (he : e<R)
    (nonzero : 0<pair d e) :
    raw a b d e q z r s ↔ q<R ∧ z<R ∧ r<R ∧ s<R ∧
      pair q z=pair a b / pair d e ∧ pair r s=pair a b % pair d e := by
  rw [division _ _ _ _ _ _ _ _ ha hb hd he]
  have unique := Nat.div_mod_unique (a:=pair a b) (b:=pair d e)
    (c:=pair r s) (d:=pair q z) nonzero
  rw [Nat.mul_comm (pair q z)]
  omega

theorem complete (a b d e : Nat) (ha : a<R) (hb : b<R) (hd : d<R) (he : e<R)
    (nonzero : 0<pair d e) : ∃ q z r s, raw a b d e q z r s := by
  let q := pair a b / pair d e
  let r := pair a b % pair d e
  have hq : q<R*R := Nat.lt_of_le_of_lt (Nat.div_le_self _ _) (bound _ _ ha hb)
  have hr : r<R*R := Nat.lt_trans (Nat.mod_lt _ nonzero) (bound _ _ hd he)
  refine ⟨q%R,q/R,r%R,r/R,(checked _ _ _ _ _ _ _ _ ha hb hd he nonzero).mpr ?_⟩
  exact ⟨by omega,by omega,by omega,by omega,Nat.mod_add_div _ _,Nat.mod_add_div _ _⟩

theorem guard (u v : Nat) (hu : u<R) (hv : v<R) :
    (u+v)%P=0 ↔ u=0 ∧ v=0 := by
  rw [Nat.mod_eq_of_lt (by omega)]
  omega

-- The slow branch reuses the original full operation. The fast branch
-- reconstructs the u512 quotient with both high words zero and retains
-- exactly the u256 remainder.
def value (x u y v d e : Nat) : Nat × Nat :=
  let n := pair x u * pair y v
  (n/pair d e,n%pair d e)

def emitted (x u y v d e : Nat) (result : Nat × Nat) : Prop :=
  if (u+v)%P=0 then
    ∃ hi lo q z r s, accepts x y hi lo ∧ raw lo hi d e q z r s ∧
      result=(pair q z,pair r s)
  else result=value x u y v d e

theorem exact (x u y v d e : Nat) (hx : x<R) (hu : u<R) (hy : y<R) (hv : v<R)
    (hd : d<R) (he : e<R) (nz : 0<pair d e) (result : Nat × Nat) :
    emitted x u y v d e result ↔ result=value x u y v d e := by
  unfold emitted
  split
  · rename_i zero
    obtain ⟨rfl,rfl⟩ := (guard u v hu hv).mp zero
    have fits : x*y<R*R :=
      Nat.lt_of_le_of_lt (Nat.mul_le_mul (show x≤R-1 by omega) (show y≤R-1 by omega)) (by decide)
    have low : x*y%R<R := Nat.mod_lt _ (by decide)
    have high : x*y/R<R := by omega
    have restore : pair (x*y%R) (x*y/R)=x*y := Nat.mod_add_div _ _
    have expected : value x 0 y 0 d e=(x*y/pair d e,x*y%pair d e) := by simp [value,pair]
    rw [expected]
    constructor
    · rintro ⟨hi,lo,q,z,r,s,witness,valid,rfl⟩
      obtain ⟨rfl,rfl⟩ := (product _ _ _ _ hx hy).mp witness
      obtain ⟨_,_,_,_,qt,rt⟩ := (checked _ _ _ _ _ _ _ _ low high hd he nz).mp valid
      rw [qt,rt,restore]
    · intro eq
      obtain ⟨q,z,r,s,valid⟩ := complete _ _ _ _ low high hd he nz
      obtain ⟨_,_,_,_,qt,rt⟩ := (checked _ _ _ _ _ _ _ _ low high hd he nz).mp valid
      refine ⟨_,_,q,z,r,s,(product _ _ _ _ hx hy).mpr ⟨rfl,rfl⟩,valid,?_⟩
      rw [qt,rt,restore,eq]
  · rfl

#print axioms product
#print axioms checked
#print axioms complete
#print axioms exact
end Guarded
