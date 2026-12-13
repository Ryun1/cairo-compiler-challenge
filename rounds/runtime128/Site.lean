namespace Checked.Runtime128
open Translation DivMod Outputs

structure Code128 where
  q : Check
  r : Check
  plus : Insn
  diff : Insn
  gap : Check
  flag : Ref
  dLimit : Insn
  qLimit : Insn
  limit : Check
  prod : Insn
  reconstruct : Insn
  deriving DecidableEq

-- The first three checks advance AP. The fourth uses AP after both
-- alternatives have rejoined and does not advance it.
def lastCheck (w : Nat) : Option Check := do
  let flags := w / 2^48
  let baseFP := flags.testBit 1
  guard (flags = 16384 + 2 * baseFP.toNat)
  return ⟨ap (offset w),⟨baseFP,offset (w / 2^16)⟩,offset (w / 2^32)⟩

-- PC 6 takes a relative branch on a scratch cell, incrementing AP on
-- both paths. The false path computes a shifted divisor at PC 8. Its
-- unconditional jump at PC 10 skips the quotient arm. Both reach PC 14.
def parse128 : List Nat → Option Code128
  | [a,b,c,d,e,f,g,h,i,j,k,l,m,n,o,p,q] => do
    guard (fields g (2048+512+4+2) (offset g) (-1) 1)
    guard (6+h=12)
    guard (fields k (256+4+2+1) (-1) (-1) 1)
    guard (10+l=14)
    return ⟨← rcDecode a, ← rcDecode b, ← decode [c,d], ← decode [e], ← rcDecode f,
      ap (offset g), ← decode [i,j], ← decode [m,n], ← lastCheck o, ← decode [p], ← decode [q]⟩
  | _ => none

def template128 (ptr x d : Ref) (idx : Int) : Code128 :=
  ⟨⟨ap 5,ptr,idx⟩,
   ⟨ap 5,ptr.move 1,idx+1⟩,
   ⟨ap (-2),ap 4,.imm 1,false,true⟩,
   ⟨d.move 3,ap (-2),.cell (ap (-3)),false,true⟩,
   ⟨ap (-3),ptr.move 4,idx+2⟩,
   ap (-3),
   ⟨ap (-3),d.move 6,.imm (W-root),false,true⟩,
   ⟨ap (-3),ap (-1),.imm (W-root),false,true⟩,
   ⟨ap (-4),ptr.move 7,idx+3⟩,
   ⟨ap (-3),d.move 7,.cell (ap (-2)),true,false⟩,
   ⟨x.move 7,ap (-3),.cell (ap (-1)),false,false⟩⟩

-- A read at a fresh range-check location necessarily produces a u128.
-- Keep every addressed range-check value, including the selected limit.
abbrev Cells := Nat × Nat × Nat × Nat

def Trace.cells (s : Trace) : Cells := (s.q,s.r,s.gap,s.limit)

def Code128.reads (p : Code128) (m : Mem) : Cells :=
  (p.q.dst.read m 0,p.r.dst.read m 1,p.gap.dst.read m 4,p.limit.dst.read m 7)

def Code128.holds (p : Code128) (m : Mem) : Prop :=
  p.q.dst.read m 0 < W ∧ p.r.dst.read m 1 < W ∧ p.plus.holds m 2 ∧ p.diff.holds m 3 ∧
  p.gap.dst.read m 4 < W ∧
  (if p.flag.read m 5 = 0 then p.dLimit else p.qLimit).holds m 6 ∧
  p.limit.dst.read m 7 < W ∧ p.prod.holds m 7 ∧ p.reconstruct.holds m 7

def scratch (m : Mem) : Trace :=
  ⟨m (ap 5),m (ap 6),m (ap 0),m (ap 1),m (ap 3),m (ap 4)⟩

theorem interprets (m : Mem) (ptr x d : Ref) (idx : Int) :
    (template128 ptr x d idx).holds m ↔
    constraints (x.read m 0) (d.read m 0) (m (ap 2)) (scratch m) := by
  unfold Code128.holds template128
  change _ ∧ _ ∧ _ ∧ _ ∧ _ ∧ (if m (ap 2) = 0 then _ else _ : Insn).holds m 6 ∧ _ ↔ _
  by_cases h : m (ap 2) = 0
  · rw [ite_eq_left h]
    simp only [Insn.holds, Ref.stable,constraints,checked,reduceCtorEq,false_or,
      selected,ite_eq_left h]
    rfl
  · rw [ite_eq_right h]
    simp only [Insn.holds, Ref.stable,constraints,checked,reduceCtorEq,false_or,
      selected,ite_eq_right h]
    rfl

-- The call arguments precede the seven AP cells used by this certificate.
-- Construct a satisfying memory while leaving the input cells untouched.
def earlier (r : Ref) := r.fp = true ∨ r.off < 0

def fill (m : Mem) (s : Trace) (flag : Nat) : Mem := fun r =>
  if r.fp || decide (r.off < 0) then m r
  else match r.off.toNat with
    | 0 => s.plus
    | 1 => s.gap
    | 2 => flag
    | 3 => s.limit
    | 4 => s.prod
    | 5 => s.q
    | 6 => s.r
    | _ => m r

theorem earlier_read (m : Mem) (s : Trace) (flag : Nat) (r : Ref) (h : earlier r) :
    r.read (fill m s flag) 0 = r.read m 0 := by
  rcases r with ⟨_|_,off⟩ <;> simp [earlier] at h <;> simp [Ref.read,fill, *]

theorem fill_spec (m : Mem) (s : Trace) (flag : Nat) :
    scratch (fill m s flag) = s ∧ fill m s flag (ap 2) = flag := by
  exact ⟨rfl,rfl⟩

structure Hints where
  dividePC : Nat
  x : Ref
  d : Ref
  q : Ref
  r : Ref
  comparePC : Nat
  lhs : Ref
  rhs : Nat
  flag : Ref
  deriving DecidableEq

structure Site128 where
  ptr : Ref
  x : Ref
  d : Ref
  idx : Int
  outPtr : Ref
  outIdx : Int
  q : Ref
  r : Ref
  delta : Nat
  pc : Nat
  hints : Hints
  words : List Nat

def Site128.valid (s : Site128) : Bool :=
  decide (
    (s.ptr.fp = true ∨ s.ptr.off < 0) ∧ (s.x.fp = true ∨ s.x.off < 0) ∧
    (s.d.fp = true ∨ s.d.off < 0) ∧ s.outPtr = s.ptr.move 7 ∧
    s.outIdx = s.idx + 4 ∧ s.q = ap (-2) ∧ s.r = ap (-1) ∧ s.delta = 7 ∧
    s.hints = ⟨s.pc,s.x,s.d,ap 5,ap 6,s.pc+6,ap 0,root,ap (-3)⟩ ∧
    parse128 s.words = some (template128 s.ptr s.x s.d s.idx))

def addresses (p : Code128) (m : Mem) : (Nat × Int) × (Nat × Int) × (Nat × Int) × (Nat × Int) :=
  ((p.q.base.read m 0,p.q.index), (p.r.base.read m 1,p.r.index),
   (p.gap.base.read m 4,p.gap.index),(p.limit.base.read m 7,p.limit.index))

-- Check all four input addresses, their concrete values and the resulting
-- builtin pointer. Project out the fresh RC cells while keeping their order.
def Certified (s : Site128) : Prop :=
  ∃ code, parse128 s.words = some code ∧ s.delta = 7 ∧
    ∀ (m : Mem) (x d : Nat), s.x.read m 0 = x → s.d.read m 0 = d → typed x d →
    let base := s.ptr.read m 0
    let idx := s.idx
    let flag := m (ap 2)
    addresses code m = ((base,idx),(base,idx+1),(base,idx+2),(base,idx+3)) ∧
    s.outPtr.read m s.delta = base ∧ s.outIdx = idx + 4 ∧
    (code.holds m ↔ admissible x d flag ∧ scratch m = expected x d flag) ∧
    (code.holds m →
      code.reads m = (expected x d flag).cells ∧
      s.q.read m s.delta = x/d ∧ s.r.read m s.delta = x%d ∧
      s.q.read m s.delta < W ∧ s.r.read m s.delta < d) ∧
    (∀ f, admissible x d f →
      let fresh := fill m (expected x d f) f
      s.ptr.read fresh 0 = base ∧ s.x.read fresh 0 = x ∧ s.d.read fresh 0 = d ∧
      fresh (ap 2) = f ∧ code.holds fresh)

theorem certify (s : Site128) (ok : s.valid) : Certified s := by
  simp only [Site128.valid,decide_eq_true_eq] at ok
  obtain ⟨ptr,earlyX,earlyD,p,idx,q,r,delta,_,parseOK⟩ := ok
  refine ⟨_,parseOK,delta,?_⟩
  intro m x d hx hd h
  dsimp only
  rw [delta,p,idx,q,r,Ref.stable]
  have exactM := interprets m s.ptr s.x s.d s.idx
  rw [hx,hd,exact_trace _ _ _ _ h] at exactM
  refine ⟨?_,rfl,rfl,exactM,?_,?_⟩
  · simp only [addresses,template128,Ref.stable]
  · intro execution
    have ok := (exactM.mp execution).2
    change (scratch m).cells = _ ∧ (scratch m).q = _ ∧ (scratch m).r = _ ∧
      (scratch m).q < _ ∧ (scratch m).r < _
    rw [ok]
    exact ⟨rfl,rfl,rfl,Nat.lt_of_le_of_lt (Nat.div_le_self x d) h.1,Nat.mod_lt x h.2.1⟩
  · intro f hf
    have x' := (earlier_read m (expected x d f) f s.x earlyX).trans hx
    have d' := (earlier_read m (expected x d f) f s.d earlyD).trans hd
    obtain ⟨hs,hflag⟩ := fill_spec m (expected x d f) f
    refine ⟨earlier_read m _ _ _ ptr,x',d',hflag,?_⟩
    rw [interprets,x',d',hflag,hs,exact_trace _ _ _ _ h]
    exact ⟨hf,rfl⟩

#print axioms certify
end Checked.Runtime128
