import Facts

-- Composition for the unmodified Staking voting power function. The
-- decoder proves the division windows. This model assumes that their
-- surrounding code implements the described tests and data flow.
namespace Dynamic.Stake
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123 + 17*2^64 : Nat)

def division (p : Plan) (x d q r : Nat) : Prop :=
  ∃ f s, raw p x d f s ∧ s.q=q ∧ s.r=r

theorem divide (p : Plan) (x d q r : Nat) (hd : d<R) (pos : 0<d)
    (small : p.bound d) (cover : p.cover x d) (fits : x/d<R) :
    division p x d q r ↔ q=x/d ∧ r=x%d := by
  constructor
  · rintro ⟨f,s,h,rfl,rfl⟩
    rw [(all _ _ _ _ _ pos (by omega) small).mp h |>.1]
    exact ⟨rfl,rfl⟩
  · rintro ⟨rfl,rfl⟩
    exact ⟨hint p (x/d),expected p x d (hint p (x/d)),
      (all _ _ _ _ _ pos (by omega) small).mpr ⟨rfl,fits,honest _ _ _ pos cover⟩,rfl,rfl⟩

-- On the failed narrowing edge the high limb must be nonzero. If it
-- were zero, the actual code asserts saved_pc = saved_pc + 1.
def split (v hi lo : Nat) : Prop :=
  hi<R ∧ lo<R ∧ v=((hi*R)%P+lo)%P ∧
  (if hi=H then (lo+(R-1))%P else (hi+(R-H))%P)<R ∧ hi≠0

theorem split_exact (v hi lo : Nat) (small : v<R*K) :
    split v hi lo ↔ R ≤ v ∧ hi=v/R ∧ lo=v%R ∧ 0<hi ∧ hi<H := by
  constructor
  · rintro ⟨qh,rh,val,g,nonzero⟩
    rw [Nat.mod_eq_of_lt (show lo+(R-1)<P by omega),
        Nat.mod_eq_of_lt (show hi+(R-H)<P by omega)] at g
    have safe : hi*R+lo<P := by split at g <;> omega
    rw [Nat.mod_add_mod,Nat.mod_eq_of_lt safe] at val
    omega
  · rintro ⟨_,rfl,rfl,_,lt⟩
    refine ⟨by omega,by omega,?_,?_,by omega⟩
    · rw [Nat.mod_add_mod,Nat.mul_comm,Nat.div_add_mod,Nat.mod_eq_of_lt (by omega)]
    · rw [ite_eq_right (Nat.ne_of_lt lt),Nat.mod_eq_of_lt (by omega)]
      omega

def narrow (v : Nat) (out : Option Nat) : Prop :=
  (v<R ∧ out=some v) ∨ ((∃ hi lo, split v hi lo) ∧ out=none)

def limit (v : Nat) := if v<R then some v else none

theorem narrow_exact (v : Nat) (small : v<R*K) (out : Option Nat) :
    narrow v out ↔ out=limit v := by
  unfold narrow limit
  by_cases h : v<R
  · have no : ¬ ∃ hi lo, split v hi lo := by
      rintro ⟨hi,lo,w⟩
      exact Nat.not_le.mpr h ((split_exact _ _ _ small).mp w).1
    simp [no,h]
  · have yes : ∃ hi lo, split v hi lo :=
      ⟨v/R,v%R,(split_exact _ _ _ small).mpr ⟨by omega,rfl,rfl,by omega,by omega⟩⟩
    simp [yes,h]

def cap (w : Nat) := (R-1)*w/K+1

def stage (x w d : Nat) (out : Option Nat) : Prop :=
  ((d+(R-K))%P<R ∧ ∃ q r t u,
    division .small x d q r ∧ division .small (r*w%P) d t u ∧
    narrow ((q*w%P+t)%P) out) ∨
  ((d+(P-K))%P<R ∧ ∃ q r,
    division (.quotient (cap w)) (x*w%P) d q r ∧ out=some q)

theorem numerator (x w : Nat) (hx : x<R) (hw : w<K) : x*w < R*K := by
  have := Nat.mul_le_mul (show x≤R by omega) (show w≤K-1 by omega)
  omega

theorem factor (x w d : Nat) (hd : 0<d) :
    x/d*w+(x%d*w)/d = x*w/d := by
  have e : x*w = x%d*w+d*(x/d*w) := by
    rw [←Nat.mul_assoc,←Nat.add_mul,Nat.mod_add_div]
  rw [e,Nat.add_mul_div_left _ _ hd,Nat.add_comm]

theorem stage_exact (x w d : Nat) (hx : x<R) (hw : w<K)
    (usable : cap w * R < P) (hd : d<R) (pos : 0<d) (out : Option Nat) :
    stage x w d out ↔ out=limit (x*w/d) := by
  have size := numerator _ _ hx hw
  have small := Nat.lt_of_le_of_lt (Nat.div_le_self (x*w) d) size
  have a : (d+(R-K))%P<R ↔ d<K := by
    rw [Nat.mod_eq_of_lt (by omega)]
    omega
  have b : (d+(P-K))%P<R ↔ K≤d := by
    by_cases h : d<K
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega
  unfold stage
  rw [a,b]
  by_cases lo : d<K
  · have bound : Plan.small.bound d := by
      exact Nat.lt_trans (Nat.mul_lt_mul_of_pos_right lo (by decide : 0<R)) (by decide : K*R<P)
    have rem := Nat.mod_lt x pos
    have rr := Nat.mul_le_mul (show x%d≤K-1 by omega) (show w≤K-1 by omega)
    have one := divide .small x d
    have first (q r : Nat) := one q r hd pos bound True.intro
      (Nat.lt_of_le_of_lt (Nat.div_le_self _ _) hx)
    have second (q r : Nat) := divide .small (x%d*w) d q r hd pos bound True.intro
      (Nat.lt_of_le_of_lt (Nat.div_le_self _ _) (by omega))
    have recombine : ((x/d*w%P+(x%d*w)/d)%P) = x*w/d := by
      rw [Nat.mod_add_mod,factor _ _ _ pos,Nat.mod_eq_of_lt (by omega)]
    simp only [lo,show ¬ K≤d by omega,false_and,true_and,or_false,first]
    have remval := Nat.mod_eq_of_lt (by omega : x%d*w<P)
    constructor
    · rintro ⟨q,r,t,u,⟨rfl,rfl⟩,eq,n⟩
      rw [remval,second] at eq
      obtain ⟨rfl,rfl⟩ := eq
      rw [recombine] at n
      exact (narrow_exact _ small _).mp n
    · intro h
      refine ⟨_,_,x%d*w/d,x%d*w%d,⟨rfl,rfl⟩,?_,?_⟩
      · rw [remval,second]
        exact ⟨rfl,rfl⟩
      · rw [recombine]
        exact (narrow_exact _ small _).mpr h
  · have hi : K≤d := by omega
    have cover : (x*w)/d < cap w := by
      have up := Nat.mul_le_mul_right w (show x≤R-1 by omega)
      exact Nat.lt_succ_of_le (Nat.le_trans (Nat.div_le_div_left hi (by omega))
        (Nat.div_le_div_right up))
    have fits : x*w/d < R :=
      (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
    have direct (q r : Nat) := divide (.quotient (cap w)) (x*w) d q r hd pos
      usable cover fits
    simp [lo,hi,Nat.mod_eq_of_lt (by omega : x*w<P),direct,limit,fits]

inductive Result where
  | ok (power : Nat)
  | zero
  | unwrap
  | overflow
  deriving DecidableEq

-- The last field addition reserves one extra range check on either edge.
def checked (a b f mark : Nat) (z : Result) : Prop :=
  mark<R ∧ if f=0 then (a+b)%P=(mark+R)%P ∧ z=.overflow
            else mark=(a+b)%P ∧ z=.ok mark

def add (a b : Nat) := if a+b<R then Result.ok (a+b) else .overflow

theorem final_check (a b : Nat) (ha : a<R) (hb : b<R) (z : Result) :
    (∃ f m, checked a b f m z) ↔ z=add a b := by
  unfold add
  constructor
  · rintro ⟨f,m,fit,h⟩
    rw [Nat.mod_eq_of_lt (by omega : a+b<P),Nat.mod_eq_of_lt (by omega : m+R<P)] at h
    split at h
    · rw [ite_eq_right (show ¬ a+b<R by omega)]
      exact h.2
    · rw [ite_eq_left (show a+b<R by omega),←h.1]
      exact h.2
  · split
    · intro h
      exact ⟨1,a+b,by omega,by simp [h,Nat.mod_eq_of_lt (by omega : a+b<P)]⟩
    · intro h
      refine ⟨0,a+b-R,by omega,?_⟩
      simp [h,Nat.sub_add_cancel (by omega : R≤a+b)]

def computation (a b d e : Nat) (z : Result) : Prop :=
  if d=0 then z=.zero else
  ∃ x, stage a 7500000000 d x ∧ match x with
  | none => z=.unwrap
  | some u =>
    ∃ y, (if e=0 then y=some 0 else stage b 2500000000 e y) ∧ match y with
    | none => z=.unwrap
    | some v => ∃ f m, checked u v f m z

def policy (a b d e : Nat) : Result :=
  if d=0 then .zero else
  let x := a*7500000000/d
  let y := if e=0 then 0 else b*2500000000/e
  if x<R then (if y<R then add x y else .unwrap) else .unwrap

theorem compose (x y : Nat) (z : Result) :
    (match limit x with
      | none => z=.unwrap
      | some u => match limit y with
        | none => z=.unwrap
        | some v => ∃ f m, checked u v f m z) ↔
    z=(if x<R then (if y<R then add x y else .unwrap) else .unwrap) := by
  by_cases hx : x<R
  · by_cases hy : y<R
    · simp only [limit,ite_eq_left hx,ite_eq_left hy]
      exact final_check x y hx hy z
    · simp [limit,hx,hy]
  · simp [limit,hx]

theorem power (a b d e : Nat) (ha : a<R) (hb : b<R) (hd : d<R) (he : e<R)
    (z : Result) : computation a b d e z ↔ z=policy a b d e := by
  have first : cap 7500000000*R<P := by decide +kernel
  have second : cap 2500000000*R<P := by decide +kernel
  by_cases zero : d=0
  · simp [computation,policy,zero]
  have term (y : Option Nat) :
      (if e=0 then y=some 0 else stage b 2500000000 e y) ↔
      y=limit (if e=0 then 0 else b*2500000000/e) := by
    by_cases h : e=0
    · simp [h,limit]
    · simp only [h,ite_false]
      exact stage_exact b 2500000000 e hb (by decide) second he (Nat.pos_of_ne_zero h) y
  have firstStage := stage_exact a 7500000000 d ha (by decide) first hd (Nat.pos_of_ne_zero zero)
  simp only [computation,policy,zero,ite_false,firstStage,term,exists_eq_left]
  exact compose (a*7500000000/d) (if e=0 then 0 else b*2500000000/e) z

#print axioms split_exact
#print axioms stage_exact
#print axioms power
end Dynamic.Stake
