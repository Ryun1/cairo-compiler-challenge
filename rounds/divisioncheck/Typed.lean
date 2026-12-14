import Decode

namespace Dynamic
open Checked Checked.Translation Checked.DivMod

structure Signature where
  x : Bounds
  d : Bounds
  q : Bounds
  r : Bounds

-- Numerical intervals are inclusive. The type of the divisor is
-- NonZero<...>. In particular d.lo=0 allows one, never zero.
def Signature.valid (a : Signature) (p : Plan) : Bool :=
  decide (a.x.lo ≤ a.x.hi ∧ a.x.hi < prime ∧
    max 1 a.d.lo ≤ a.d.hi ∧ a.d.hi ≤ W ∧
    a.q.lo = a.x.lo / a.d.hi ∧ a.q.hi = a.x.hi / max 1 a.d.lo ∧
    a.r.lo = 0 ∧ a.r.hi + 1 = a.d.hi ∧ a.q.hi < W ∧
    (if p = .small then a.d.hi else p.cap)*W < prime) &&
  match p with
  | .small => true
  | .quotient c => decide (a.q.hi < c)
  | .split c => decide (a.x.hi < c*c)

theorem typed (a : Signature) (p : Plan) (ok : a.valid p)
    (x d : Nat) (hx : inRange x a.x) (hd : inRange d a.d) (pos : 0 < d) :
    d ≤ W ∧ p.bound d ∧ p.cover x d ∧ x/d < W ∧
    inRange (x/d) a.q ∧ inRange (x%d) a.r := by
  simp only [Signature.valid,Bool.and_eq_true,decide_eq_true_eq] at ok
  obtain ⟨⟨_,_,_,width,qlo,qhi,rlo,rhi,fit,small⟩,valid⟩ := ok
  have floor : max 1 a.d.lo ≤ d := by have := hd.1; omega
  have hi : x/d ≤ a.q.hi := by
    rw [qhi]
    exact Nat.le_trans (Nat.div_le_div_right hx.2)
      (Nat.div_le_div_left floor (by omega))
  have lo : a.q.lo ≤ x/d := by
    rw [qlo]
    exact Nat.le_trans (Nat.div_le_div_right hx.1) (Nat.div_le_div_left hd.2 pos)
  refine ⟨Nat.le_trans hd.2 width,?_,?_,Nat.lt_of_le_of_lt hi fit,
          ⟨lo,hi⟩,?_,?_⟩
  · unfold Plan.bound
    by_cases short : p = .small
    · rw [ite_eq_left short] at small ⊢
      exact Nat.lt_of_le_of_lt (Nat.mul_le_mul_right W hd.2) small
    · rw [ite_eq_right short] at small ⊢
      exact small
  · cases p with
    | small => exact True.intro
    | quotient c => exact Nat.lt_of_le_of_lt hi (of_decide_eq_true valid)
    | split c => exact Nat.lt_of_le_of_lt hx.2 (of_decide_eq_true valid)
  · omega
  · have := Nat.lt_of_lt_of_le (Nat.mod_lt x pos) hd.2
    omega

inductive Hint where
  | div (pc : Nat) (x d q r : Ref)
  | test (pc : Nat) (q : Ref) (cap : Nat) (flag : Ref)
  deriving DecidableEq

structure Site where
  sig : Signature
  plan : Plan
  ptr : Ref
  index : Int
  x : Ref
  d : Ref
  nextPtr : Ref
  nextIndex : Int
  q : Ref
  r : Ref
  delta : Nat
  pc : Nat
  hints : List Hint
  words : List Nat

def recipe (p : Plan) (pc : Nat) (x d : Ref) : List Hint :=
  let k : Int := p.delta
  let first := Hint.div pc x d (ap (k-2)) (ap (k-1))
  match p with
  | .split c => [first,.test (pc+6) (ap 0) c (ap (-3))]
  | _ => [first]

def Site.valid (a : Site) : Bool :=
  a.sig.valid a.plan && decide (
    (a.ptr.fp = true ∨ a.ptr.off < 0) ∧
    (a.x.fp = true ∨ a.x.off < 0) ∧ (a.d.fp = true ∨ a.d.off < 0) ∧
    a.ptr ≠ a.x ∧ a.ptr ≠ a.d ∧ 0 ≤ a.index ∧
    a.nextPtr = a.ptr.move a.plan.delta ∧ a.nextIndex = a.index + a.plan.rcs ∧
    a.q = ap (-2) ∧ a.r = ap (-1) ∧ a.delta = a.plan.delta ∧
    a.hints = recipe a.plan a.pc a.x a.d ∧
    parseWindow a.words = some (shape a.plan a.ptr a.x a.d a.index))

-- The input, divisor, and builtin base live in earlier AP or FP slots.
-- The builtin segment is separate and the next cells are fresh. Project
-- out each fresh cell by requiring its value to fit in 128 bits.
def Certified (a : Site) : Prop :=
  let p := a.plan
  ∃ c, parseWindow a.words = some c ∧ a.hints = recipe p a.pc a.x a.d ∧
    ∀ (m : Mem),
      let x := a.x.read m 0
      let d := a.d.read m 0
      let base := a.ptr.read m 0
      let flag := select p m
      inRange x a.sig.x → inRange d a.sig.d → 0<d →
      c.accesses m = ordered p base a.index (scratch p m) ∧
      a.nextPtr.read m a.delta = base ∧ a.nextIndex = a.index + p.rcs ∧
      (c.holds m ↔ scratch p m = expected p x d flag ∧ allowed p (x/d) d flag) ∧
      (c.holds m → a.q.read m a.delta = x/d ∧ a.r.read m a.delta = x%d ∧
        inRange (a.q.read m a.delta) a.sig.q ∧ inRange (a.r.read m a.delta) a.sig.r) ∧
      (let f := hint p (x/d)
       let mem := install p m (expected p x d f) f
       c.holds mem ∧ a.ptr.read mem 0 = base ∧ a.x.read mem 0 = x ∧
       a.d.read mem 0 = d ∧ a.q.read mem a.delta = x/d ∧ a.r.read mem a.delta = x%d)

theorem certify (a : Site) (ok : a.valid) : Certified a := by
  simp only [Site.valid,Bool.and_eq_true,decide_eq_true_eq] at ok
  obtain ⟨sig,ptr,priorX,priorD,_,_,_,out,nextIndex,q,r,delta,hints,parsed⟩ := ok
  refine ⟨_,parsed,hints,?_⟩
  intro m x d base flag hx hd pos
  obtain ⟨width,bound,cover,fit,tq,tr⟩ := typed _ _ sig x d hx hd pos
  rw [out,delta,q,r]
  refine ⟨checks ..,Ref.stable ..,nextIndex,?_,?_,?_⟩
  · rw [interpret,all _ _ _ _ _ pos width bound,and_iff_right fit]
  · intro holds
    rw [interpret,all _ _ _ _ _ pos width bound] at holds
    have qt := congrArg Cells.q holds.1
    have rt := congrArg Cells.r holds.1
    have qs : (ap (-2)).read m a.plan.delta = x/d := by
      cases h : a.plan <;> rw [h] at qt <;> exact qt
    have rs : (ap (-1)).read m a.plan.delta = x%d := by
      cases h : a.plan <;> rw [h] at rt <;> exact rt
    rw [qs,rs]
    exact ⟨rfl,rfl,tq,tr⟩
  · obtain ⟨eq,sel,qt,rt⟩ := fresh a.plan m x d
    refine ⟨?_,preserve _ _ _ _ _ ptr,preserve _ _ _ _ _ priorX,
            preserve _ _ _ _ _ priorD,qt,rt⟩
    rw [interpret,preserve _ _ _ _ _ priorX,preserve _ _ _ _ _ priorD,
        all _ _ _ _ _ pos width bound,sel,eq]
    exact ⟨rfl,fit,honest _ _ _ pos cover⟩

#print axioms typed
#print axioms certify
end Dynamic
