import Spec
namespace Weight
open Dynamic Dynamic.Stake

local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)
local notation "H" => (2^123 + 17*2^64 : Nat)

-- A term independent of any high and low guesses, including guesses
-- supplied later in the computation.
def At (i : Input) (v : Term) (n : Nat) := ∀ h l, v.val i h l = n

def After (i : Input) (mode : Bool) (z : Answer) (k : Term → Script)
    (post : Nat → Prop) : Prop :=
  ∀ v n, At i v n → n<R → ∀ h l, (k v).run i mode z h l ↔ post n

def next (v : Nat) (post : Nat → Prop) (z : Answer) :=
  if v<R then post v else z=report .unwrap

theorem zero_mark (v : Nat) (fit : v<R) :
    (v+(P-H))%P=0 ↔ v=H := by
  by_cases h : H≤v
  · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega

theorem overflow (i : Input) (mode : Bool) (z : Answer) (h l : Nat)
    (v : Term) (n : Nat) (hv : At i v n) (size : n<R*K) :
    (failure v).run i mode z h l ↔ R≤n ∧ z=report .unwrap := by
  unfold At at hv
  unfold failure
  simp only [Script.run,Term.val,hv]
  constructor
  · rintro ⟨q,r,_,hq,hr,rest⟩
    have zero := zero_mark q hq
    simp only [zero] at rest
    have good : Dynamic.Stake.split n q r ∧ z=report .unwrap := by
      by_cases top : q=H
      · rw [ite_eq_left top] at rest
        have nz : q≠0 := by omega
        simp only [nz,ite_false] at rest
        exact ⟨⟨hq,hr,rest.1,by rw [ite_eq_left top]; exact rest.2.1,nz⟩,rest.2.2⟩
      · rw [ite_eq_right top] at rest
        have nz : q≠0 := fun hq => by simpa only [hq,ite_true] using rest.2.2
        simp only [nz,ite_false] at rest
        exact ⟨⟨hq,hr,rest.1,by rw [ite_eq_right top]; exact rest.2.1,nz⟩,rest.2.2⟩
    exact ⟨((split_exact _ _ _ size).mp good.1).1,good.2⟩
  · rintro ⟨big,tag⟩
    have data := (split_exact n (n/R) (n%R) size).mpr ⟨big,rfl,rfl,by omega,by omega⟩
    refine ⟨_,_,fun _ => ⟨rfl,rfl⟩,data.1,data.2.1,data.2.2.1,?_⟩
    have top : n/R≠H := by omega
    simp only [zero_mark _ data.1,top,data.2.2.2.2,ite_false]
    exact ⟨by simpa only [top,ite_false] using data.2.2.2.1,tag⟩

theorem cast (i : Input) (mode : Bool) (z : Answer) (h l : Nat)
    (v : Term) (n : Nat) (hv : At i v n) (size : n<R*K)
    (k : Term → Script) (post : Nat → Prop) (cont : After i mode z k post) :
    (Script.pick false v (.num R) (failure v) (.check v (k v))).run i mode z h l ↔
      next n post z := by
  rw [Script.run,Script.run,overflow _ _ _ _ _ _ _ hv size,hv,Term.val]
  by_cases fit : n<R
  · simp [next,select,fit,Nat.not_le_of_lt fit,cont v n hv fit]
  · simp [next,select,fit,Nat.le_of_not_gt fit]

theorem small_plan (d n : Nat) (pos : 0<d) (small : d<K) (size : n<R) :
    Valid .small n d := by
  refine ⟨pos,by omega,?_,True.intro,Nat.lt_of_le_of_lt (Nat.div_le_self _ _) size⟩
  exact Nat.lt_trans (Nat.mul_lt_mul_of_pos_right small (by decide : 0<R)) (by decide : K*R<P)

theorem low (i : Input) (mode : Bool) (z : Answer) (h l : Nat)
    (a b : Term) (x d w : Nat) (ha : At i a x) (hb : At i b d)
    (hx : x<R) (pos : 0<d) (small : d<K) (hw : w<K)
    (k : Term → Script) (post : Nat → Prop) (cont : After i mode z k post) :
    (lower a b w k).run i mode z h l ↔ next (x*w/d) post z := by
  unfold At at ha hb
  have size := numerator _ _ hx hw
  have fit := Nat.lt_of_le_of_lt (Nat.div_le_self (x*w) d) size
  have := Nat.mod_lt x pos
  have m := Nat.mul_le_mul (show x%d≤K-1 by omega) (show w≤K-1 by omega)
  have smallRem : x%d*w<R := by omega
  let extra := Term.mul (.rem a b) (.num w)
  have he : At i extra (x%d*w) := by
    intro g t
    simp only [extra,Term.val,ha,hb,Nat.mod_eq_of_lt (by omega : x%d*w<P)]
  let v := Term.add (.mul (.div a b) (.num w)) (.div extra b)
  have hv : At i v (x*w/d) := by
    intro g t
    simp only [v,extra,Term.val,ha,hb,Nat.mod_eq_of_lt (by omega : x%d*w<P),Nat.mod_add_mod,factor _ _ _ pos,
               Nat.mod_eq_of_lt (by omega : x*w/d<P)]
  unfold lower
  rw [Script.run,ha,hb,gate_ok _ _ _ (small_plan d x pos small hx),
      Script.run,he,hb,gate_ok _ _ _ (small_plan d _ pos small smallRem)]
  exact cast _ _ _ _ _ _ _ hv fit _ _ cont

theorem high (i : Input) (mode : Bool) (z : Answer) (h l : Nat)
    (a b : Term) (x d w : Nat) (ha : At i a x) (hb : At i b d)
    (hx : x<R) (hd : d<R) (large : K≤d) (hw : w<K)
    (usable : cap w*R<P)
    (k : Term → Script) (post : Nat → Prop) (cont : After i mode z k post) :
    (upper a b w k).run i mode z h l ↔ next (x*w/d) post z := by
  unfold At at ha hb
  have size := numerator _ _ hx hw
  have pos : 0<d := by omega
  have fit : x*w/d<R := (Nat.div_lt_iff_lt_mul pos).mpr (by omega)
  have cover : x*w/d<cap w := by
    have num := Nat.mul_le_mul_right w (show x≤R-1 by omega)
    exact Nat.lt_succ_of_le (Nat.le_trans (Nat.div_le_div_left large (by omega))
        (Nat.div_le_div_right num))
  have good : Valid (.quotient (cap w)) (x*w) d :=
    ⟨pos,by omega,usable,cover,fit⟩
  have he : At i (.mul a (.num w)) (x*w) := by
    intro g t
    simp only [Term.val,ha,Nat.mod_eq_of_lt (by omega : x*w<P)]
  have hv : At i (.div (.mul a (.num w)) b) (x*w/d) := by
    intro g t
    rw [Term.val,he,hb]
  unfold upper next
  rw [Script.run,he,hb,gate_ok _ _ _ good,ite_eq_left fit]
  exact cont _ _ hv fit _ _

theorem term (i : Input) (mode : Bool) (z : Answer) (h l : Nat)
    (a b : Term) (x d w : Nat) (ha : At i a x) (hb : At i b d)
    (hx : x<R) (hd : d<R) (pos : 0<d) (hw : w<K) (usable : cap w*R<P)
    (k : Term → Script) (post : Nat → Prop) (cont : After i mode z k post) :
    (Weight.stage a b w k).run i mode z h l ↔ next (x*w/d) post z := by
  unfold At at hb
  unfold Weight.stage
  rw [Script.run,Script.run,Script.run]
  simp only [Term.val,hb]
  by_cases below : d<K
  · have a := low i mode z h l a b x d w ha hb hx pos below hw k post cont
    have pick : R≤(d+(P-K))%P := by rw [Nat.mod_eq_of_lt (by omega)]; omega
    have good : (d+(R-K))%P<R := by rw [Nat.mod_eq_of_lt (by omega)]; omega
    simp [select,pick,Nat.not_lt_of_le pick,good,a]
  · have a := high i mode z h l a b x d w ha hb hx hd (by omega) hw usable k post cont
    have pick : (d+(P-K))%P<R := by
      rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega
    have bad : R≤(d+(R-K))%P := by rw [Nat.mod_eq_of_lt (by omega)]; omega
    simp [select,pick,Nat.not_le_of_lt pick,Nat.not_lt_of_le bad,a]

#print axioms term
end Weight

namespace Weight
open Dynamic.Stake
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)

theorem final (i : Input) (mode : Bool) (z : Answer) (a : Term)
    (x : Nat) (ha : At i a x) (hx : x<R) :
    After i mode z (total a) (fun y => z=report (add x y)) := by
  intro b y hb hy h l
  unfold At at ha hb
  unfold total
  simp only [Script.run,Term.val,ha,hb,Nat.mod_eq_of_lt (by omega : x+y<P),
    add,report]
  by_cases fit : x+y<R
  · have contradiction : R≤(x+y+P-R)%P := by
      rw [Nat.mod_eq_of_lt (by omega)]
      omega
    simp only [Nat.not_lt_of_le contradiction,fit,ite_true]
    simp [select]
  · have good : (x+y+P-R)%P<R := by
      rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
      omega
    simp only [good,fit,ite_false]
    simp [select]

def second (v : Term) : Script :=
  .test .stakeTotal (total v (.num 0)) (stage .stake .stakeTotal 2500000000 (total v))

def part (i : Input) : Nat := if i.e=0 then 0 else i.b*2500000000/i.e

theorem continuation (i : Input) (mode : Bool) (z : Answer) (hb : i.b<R) (he : i.e<R) :
    After i mode z second
      (fun x => next (part i) (fun y => z=report (add x y)) z) := by
  intro a x ha hx h l
  have body := final i mode z a x ha hx
  unfold second part
  rw [Script.run,Term.val]
  by_cases skipped : i.e=0
  · rw [ite_eq_left skipped,ite_eq_left skipped]
    have zero : At i (.num 0) 0 := fun _ _ => rfl
    exact body _ 0 zero (by decide) _ _
  · rw [ite_eq_right skipped,ite_eq_right skipped]
    exact term i mode z h l .stake .stakeTotal i.b i.e 2500000000
      (fun _ _ => rfl) (fun _ _ => rfl) hb he (Nat.pos_of_ne_zero skipped)
      (by decide) (by decide +kernel) _ _ body

theorem packet_result (x y : Nat) (z : Answer) :
    next x (fun u => next y (fun v => z=report (add u v)) z) z ↔
    z=report (if x<R then (if y<R then add x y else .unwrap) else .unwrap) := by
  by_cases a : x<R <;> by_cases b : y<R <;> simp [next,a,b]

theorem verified (i : Input) (mode : Bool) (z : Answer)
    (ha : i.a<R) (hb : i.b<R) (hd : i.d<R) (he : i.e<R) :
    spec.run i mode z 0 0 ↔ z=report (policy i.a i.b i.d i.e) := by
  unfold spec policy
  rw [Script.run,Term.val]
  by_cases empty : i.d=0
  · rw [ite_eq_left empty,ite_eq_left empty, Script.run]
    rfl
  · rw [ite_eq_right empty,ite_eq_right empty]
    have t := term i mode z 0 0 .base .baseTotal i.a i.d 7500000000
      (fun _ _ => rfl) (fun _ _ => rfl) ha hd (Nat.pos_of_ne_zero empty)
      (by decide) (by decide +kernel) _ _ (continuation i mode z hb he)
    exact t.trans (packet_result (i.a*7500000000/i.d) (part i) z)

theorem limitChecks : spec.builtin = 18 := by decide +kernel

#print axioms verified
#print axioms limitChecks
end Weight
