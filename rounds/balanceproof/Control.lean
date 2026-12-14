import Fork

namespace Ledger.Control
open Checked.Reduction

-- These functions have two separately closed subtraction regions.
-- A check, demanded intermediate or checked addition prevents joining.
inductive Kind where
  | middle | observe | restore
  deriving DecidableEq

inductive Packet where
  | ok (value : Nat)
  | debit | credit | checkpoint
  deriving DecidableEq

structure Trace where
  packet : Packet
  rc : List Nat

def Borrow (b d : Nat) (r : Reply) :=
  ∃ t : Int, (0≤t ∧ t<P ∧ norm b=norm (t+norm (5*(d:Int)))) ∧
    ∃ f, Split t.toNat f r

def debit (b d : Nat) : Reply := first (norm ((b:Int)-5*(d:Int))).toNat

theorem exact_debit (b d : Nat) (r : Reply) : Borrow b d r ↔ r=debit b d := by
  have small : (norm ((b:Int)-5*(d:Int))).toNat<P := by
    have := canonical ((b:Int)-5*(d:Int))
    omega
  simp only [Borrow,subSolve,exists_eq_left,Ledger.split _ _ small,debit]
  constructor
  · rintro ⟨_,_,rfl⟩; rfl
  · rintro rfl
    by_cases ok : (norm ((b:Int)-5*(d:Int))).toNat<W
    · exact ⟨1,by simp [ok],rfl⟩
    · exact ⟨0,by simp [ok],rfl⟩

theorem amount (b d : Nat) (hb : b<W) (hd : d<W) :
    (debit b d).out=if 5*d≤b then some (b-5*d) else none := by
  have limit : 5*W≤2^250 := by decide
  unfold debit first
  rw [show 5*(d:Int)=((5*d:Nat):Int) by simp]
  by_cases cover : 5*d≤b
  · rw [←Int.ofNat_sub cover,positive _ (by omega),ite_eq_left (by omega : b-5*d<W),
        ite_eq_left cover]
  · have high := negative b (5*d) (by omega) (by omega)
    rw [ite_eq_right (Nat.not_lt_of_le high),ite_eq_right cover]
    rfl

def Credit (b d : Nat) (r : Reply) :=
  let total := (b+d)%P
  (∃ f, f≠(0:Nat) ∧ total<W ∧ r=⟨some total,[total]⟩) ∨
  (∃ f, f=(0:Nat) ∧ ∃ u, u<W ∧ total=(u+W)%P ∧ r=⟨none,[u]⟩)

def credit (b d : Nat) : Reply :=
  if b+d<W then ⟨some (b+d),[b+d]⟩ else ⟨none,[b+d-W]⟩

theorem exact_credit (b d : Nat) (hb : b<W) (hd : d<W) (r : Reply) :
    Credit b d r ↔ r=credit b d := by
  have large : 2*W<P := by decide
  unfold Credit credit
  rw [Nat.mod_eq_of_lt (by omega : b+d<P)]
  by_cases fit : b+d<W
  · rw [ite_eq_left fit]
    constructor
    · rintro (⟨_,_,_,rfl⟩|⟨_,_,u,h,e,_⟩)
      · rfl
      · rw [Nat.mod_eq_of_lt (by omega)] at e
        omega
    · rintro rfl; exact .inl ⟨1,by decide,fit,rfl⟩
  · rw [ite_eq_right fit]
    constructor
    · rintro (⟨_,_,bad,_⟩|⟨_,_,u,h,e,rfl⟩)
      · contradiction
      · rw [Nat.mod_eq_of_lt (by omega)] at e
        rw [show b+d-W=u by omega]
    · rintro rfl
      exact .inr ⟨0,rfl,_,by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega,rfl⟩

def finish (k : Kind) (intermediate : Nat) (rc : List Nat) (last : Reply) : Trace :=
  let out := match last.out with
    | none => Packet.debit
    | some x => .ok (if k=.observe then intermediate else x)
  ⟨out,rc++last.cells⟩

def charged (x : Nat) (used : List Nat) (add : Reply) (z : Trace) : Prop :=
  match add.out with
    | none => z=⟨.credit,used++add.cells⟩
    | some t => ∃ last, Borrow t x last ∧ z=finish .restore t (used++add.cells) last

def next (k : Kind) (x y : Nat) (prior : Reply) (z : Trace) : Prop :=
  match prior.out with
    | none => z=⟨.debit,prior.cells⟩
    | some v =>
      match k with
        | .restore => ∃ add, Credit v y add ∧ charged x prior.cells add z
        | .middle | .observe =>
          if k=.middle ∧ y=0 then z=⟨.checkpoint,prior.cells⟩ else
            ∃ last, Borrow v y last ∧ z=finish k v prior.cells last

def Run (k : Kind) (b x y : Nat) (z : Trace) :=
  ∃ prior, Borrow b x prior ∧ next k x y prior z

-- Independent source order, without a modular encoding.
def policy (k : Kind) (b x y : Nat) : Packet :=
  if b<5*x then .debit else
  let v := b-5*x
  match k with
    | .restore =>
      if v+y≥W then .credit else if v+y<5*x then .debit else .ok (v+y-5*x)
    | .middle => if y=0 then .checkpoint else if v<5*y then .debit else .ok (v-5*y)
    | .observe => if v<5*y then .debit else .ok v

def trace (k : Kind) (b x y : Nat) : Trace :=
  let cells := (debit b x).cells
  if b<5*x then ⟨.debit,cells⟩ else
  let v := b-5*x
  match k with
    | .restore =>
      let used := cells++(credit v y).cells
      if v+y≥W then ⟨.credit,used⟩ else finish k (v+y) used (debit (v+y) x)
    | .middle => if y=0 then ⟨.checkpoint,cells⟩ else finish k v cells (debit v y)
    | .observe => finish k v cells (debit v y)

theorem exact (k : Kind) (b x y : Nat) (hb : b<W) (hx : x<W) (hy : y<W) (z : Trace) :
    Run k b x y z ↔ z=trace k b x y := by
  simp only [Run,exact_debit,exists_eq_left,next,amount _ _ hb hx,trace]
  by_cases out : b<5*x
  · simp [out,Nat.not_le_of_lt out]
  have hv : b-5*x<W := by omega
  simp only [out,Nat.le_of_not_gt out,ite_true,ite_false]
  cases k with
  | restore =>
    simp only [exact_credit _ _ hv hy,exists_eq_left,charged,credit,exact_debit]
    by_cases good : b-5*x+y<W
    · simp [good,Nat.not_le_of_lt good]
    · simp [good,Nat.le_of_not_gt good]
  | middle => by_cases checkpoint : y=0 <;> simp [checkpoint]
  | observe => simp

theorem visible (k : Kind) (b x y : Nat) (hb : b<W) (hx : x<W) (hy : y<W) :
    (trace k b x y).packet=policy k b x y := by
  simp only [trace,policy,finish]
  by_cases out : b<5*x
  · simp [out]
  have hv : b-5*x<W := by omega
  cases k <;> simp only [out,ite_false]
  · by_cases checkpoint : y=0
    · simp [checkpoint]
    · by_cases low : b-5*x<5*y
      · simp [checkpoint,amount _ _ hv hy,low,Nat.not_le_of_lt low]
      · simp [checkpoint,amount _ _ hv hy,low,Nat.le_of_not_gt low]
  · by_cases low : b-5*x<5*y
    · simp [amount _ _ hv hy,low,Nat.not_le_of_lt low]
    · simp [amount _ _ hv hy,low,Nat.le_of_not_gt low]
  · by_cases over : b-5*x+y≥W
    · simp [over]
    have fits := Nat.lt_of_not_ge over
    by_cases low : b-5*x+y<5*x
    · simp [over,amount _ _ fits hx,low,Nat.not_le_of_lt low]
    · simp [over,amount _ _ fits hx,low,Nat.le_of_not_gt low]

#print axioms exact
#print axioms visible
end Ledger.Control
