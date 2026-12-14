import Vector

namespace Ledger
open Checked.Reduction

def norm (z : Int) := z % (P:Int)

theorem canonical (z : Int) : 0≤norm z ∧ norm z<P :=
  ⟨Int.emod_nonneg _ (by decide),Int.emod_lt_of_pos _ (by decide)⟩

theorem subSolve (x y z : Int) :
    (0≤z ∧ z<P ∧ norm x=norm (z+norm y)) ↔ z=norm (x-y) := by
  constructor
  · rintro ⟨lo,hi,h⟩
    unfold norm at *
    rw [Int.sub_emod,h,Int.emod_sub_emod,Int.add_sub_cancel,
        Int.emod_eq_of_lt lo hi]
  · rintro rfl
    refine ⟨(canonical _).1,(canonical _).2,?_⟩
    unfold norm
    rw [←Int.add_emod,Int.sub_add_cancel]

inductive Reg where
  | arg (i : Nat)
  | prev (i : Nat)
  deriving DecidableEq

-- AP offsets count backwards from the next free slot. No implicit
-- stack reads are admitted by the address checker.
def Reg.vec (stack : List Vec) : Reg → Vec
  | .arg i => one i
  | .prev i => stack[i]?.getD []

def Reg.val (xs : List Nat) (m : List Int) : Reg → Int
  | .arg i => norm (xs[i]?.getD 0)
  | .prev i => m[i]?.getD 0

inductive Op where
  | credit (a b : Reg)
  | debit (a b : Reg)
  | mul (a : Reg) (k : Nat)
  deriving DecidableEq

def Op.vec (stack : List Vec) : Op → Vec
  | .credit a b => add (a.vec stack) (b.vec stack)
  | .debit a b => add (a.vec stack) (scale (-1) (b.vec stack))
  | .mul a k => scale k (a.vec stack)

def Op.holds (xs : List Nat) (m : List Int) (t : Int) : Op → Prop
  | .credit a b => t=norm (a.val xs m+b.val xs m)
  | .debit a b => 0≤t ∧ t<P ∧ a.val xs m=norm (t+b.val xs m)
  | .mul a k => t=norm (norm k*a.val xs m)

def Mirror (xs : List Nat) (m : List Int) (stack : List Vec) :=
  ∀ i : Nat, m[i]?.getD 0 = norm (dot (stack[i]?.getD []) xs)

theorem lookup (xs : List Nat) (m : List Int) (stack : List Vec)
    (ok : Mirror xs m stack) (r : Reg) :
    r.val xs m=norm (dot (r.vec stack) xs) := by
  cases r with
  | arg i => simp only [Reg.val,Reg.vec,basis]
  | prev i => exact ok i

theorem exactOp (xs : List Nat) (m : List Int) (stack : List Vec)
    (ok : Mirror xs m stack) (op : Op) (t : Int) :
    op.holds xs m t ↔ t=norm (dot (op.vec stack) xs) := by
  cases op with
  | credit a b =>
    rw [Op.holds,Op.vec,plus,lookup _ _ _ ok,lookup _ _ _ ok]
    unfold norm
    rw [←Int.add_emod]
  | debit a b =>
    rw [Op.holds,Op.vec,plus,times,lookup _ _ _ ok,lookup _ _ _ ok,subSolve,
      Int.neg_one_mul,←Int.sub_eq_add_neg]
  | mul a k =>
    rw [Op.holds,Op.vec,times,lookup _ _ _ ok]
    unfold norm
    rw [←Int.mul_emod]

def coeffs : List Op → List Vec → Vec
  | [],stack => stack.headD []
  | op::ops,stack => coeffs ops (op.vec stack :: stack)

def Tape (xs : List Nat) : List Op → List Int → Int → Prop
  | [],m,result => result=m.headD 0
  | op::ops,m,result => ∃ v, op.holds xs m v ∧ Tape xs ops (v::m) result

theorem exactTape (xs : List Nat) (ops : List Op) (m : List Int) (stack : List Vec)
    (ok : Mirror xs m stack) (z : Int) :
    Tape xs ops m z ↔ z=norm (dot (coeffs ops stack) xs) := by
  induction ops generalizing m stack with
  | nil =>
    rw [Tape,coeffs]
    have h := ok 0
    cases m <;> cases stack <;> exact Iff.of_eq (congrArg (Eq z) h)
  | cons op ops ih =>
    simp only [Tape,exactOp _ _ _ ok,exists_eq_left,coeffs]
    apply ih
    intro i
    cases i with
    | zero => rfl
    | succ i => simpa using ok i

theorem arithmetic (xs : List Nat) (ops : List Op) (z : Int) :
    Tape xs ops [] z ↔ z=norm (dot (coeffs ops []) xs) :=
  exactTape xs ops [] [] (fun _ => by simp [norm,dot]) z

#print axioms arithmetic
end Ledger
