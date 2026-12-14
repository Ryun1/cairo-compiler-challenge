import Domain
import Facts

namespace Dynamic
open Checked Checked.Translation Checked.DivMod

inductive Extra where
  | none
  | quotient (shift : Insn) (check : Check)
  | split (flag : Ref) (byD byQ : Insn) (check : Check)
  deriving DecidableEq

structure Code where
  q : Check
  r : Check
  inc : Insn
  diff : Insn
  gap : Check
  extra : Extra
  prod : Insn
  eq : Insn
  deriving DecidableEq

-- The final RC test on either wide plan does not advance AP.
def lastCheck (w : Nat) : Option Check := do
  let flags := w / 2^48
  let fp := flags.testBit 1
  guard (flags = 16384 + 2*fp.toNat)
  return ⟨ap (offset w),⟨fp,offset (w/2^16)⟩,offset (w/2^32)⟩

def control (w flags : Nat) : Bool :=
  decide (w / 2^48 = flags ∧ offset (w/2^16) = -1 ∧ offset (w/2^32) = 1)

-- For the split, branch if nonzero using the current AP, advance AP
-- on both edges and rejoin at the same lastCheck. Verify both targets.
def parseWindow : List Nat → Option Code
  | [r,i,k,d,g,q,p,s] => do
    return ⟨← rcDecode q, ← rcDecode r, ← decode [i,k], ← decode [d], ← rcDecode g,
            .none, ← decode [p], ← decode [s]⟩
  | [q,r,i,k,d,g,a,b,t,p,s] => do
    return ⟨← rcDecode q, ← rcDecode r, ← decode [i,k], ← decode [d], ← rcDecode g,
            .quotient (← decode [a,b]) (← lastCheck t), ← decode [p], ← decode [s]⟩
  | [q,r,i,k,d,g,j,m,a,b,h,n,c,e,t,p,s] => do
    guard (control j (2048+512+4+2) && control h (256+4+2+1))
    guard (offset h = -1 ∧ m=6 ∧ n=4)
    return ⟨← rcDecode q, ← rcDecode r, ← decode [i,k], ← decode [d], ← rcDecode g,
            .split (ap (offset j)) (← decode [a,b]) (← decode [c,e]) (← lastCheck t),
            ← decode [p], ← decode [s]⟩
  | _ => none

def Plan.delta : Plan → Nat
  | .small => 5
  | .quotient _ => 6
  | .split _ => 7

def Plan.rcs (p : Plan) : Int := if p = .small then 3 else 4

def shape (p : Plan) (ptr x d : Ref) (i : Int) : Code :=
  let k := p.delta
  let div : Insn := ⟨ap (-3),d.move k,.cell (ap (-2)),true,false⟩
  let eq : Insn := ⟨x.move k,ap (-3),.cell (ap (-1)),false,false⟩
  let last : Check := ⟨ap (-4),ptr.move k,i+3⟩
  let byQ : Insn := ⟨ap (-3),ap (-1),.imm (W-p.cap),false,true⟩
  let byD : Insn := ⟨ap (-3),d.move 6,.imm (W-p.cap),false,true⟩
  match p with
  | .small =>
    ⟨⟨ap (-1),ptr.move 4,i+2⟩,⟨ap 4,ptr,i⟩,
     ⟨ap (-1),ap 3,.imm 1,false,true⟩,
     ⟨d.move 2,ap (-1),.cell (ap (-2)),false,true⟩,
     ⟨ap (-2),ptr.move 3,i+1⟩,.none,div,eq⟩
  | .quotient _ | .split _ =>
    ⟨⟨ap (k-2),ptr,i⟩,⟨ap (k-2),ptr.move 1,i+1⟩,
     ⟨ap (-2),ap (k-3),.imm 1,false,true⟩,
     ⟨d.move 3,ap (-2),.cell (ap (-3)),false,true⟩,
     ⟨ap (-3),ptr.move 4,i+2⟩,
     if k=6 then .quotient byQ last else .split (ap (-3)) byD byQ last,div,eq⟩

def select (p : Plan) (m : Mem) : Nat :=
  if p.delta=7 then m (ap 2) else 0

def scratch (p : Plan) (m : Mem) : Cells :=
  let k : Int := p.delta
  ⟨m (ap (k-2)), m (ap (k-1)), m (ap 0), m (ap 1), m (ap (k-3)),
   if k=5 then 0 else m (ap (k-4))⟩

def Code.holds (c : Code) (m : Mem) : Prop :=
  let (qAt,rAt,k) := match c.extra with
    | .none => (4,0,5)
    | .quotient .. => (0,1,6)
    | .split .. => (0,1,7)
  c.r.dst.read m rAt < W ∧ c.inc.holds m (rAt+1) ∧ c.diff.holds m (rAt+2) ∧
  c.gap.dst.read m (rAt+3) < W ∧ c.q.dst.read m qAt < W ∧
  (match c.extra with
    | .none => True
    | .quotient a chk => a.holds m 5 ∧ chk.dst.read m 6 < W
    | .split f a b chk =>
        (if f.read m 5 = 0 then a else b).holds m 6 ∧ chk.dst.read m 7 < W) ∧
  c.prod.holds m k ∧ c.eq.holds m k

def access (v : Check) (m : Mem) (k : Nat) :=
  (v.base.read m k,v.index,v.dst.read m k)

def Code.accesses (c : Code) (m : Mem) :=
  match c.extra with
  | .none => [access c.r m 0,access c.gap m 3,access c.q m 4]
  | .quotient _ chk => [access c.q m 0,access c.r m 1,access c.gap m 4,access chk m 6]
  | .split _ _ _ chk => [access c.q m 0,access c.r m 1,access c.gap m 4,access chk m 7]

def ordered (p : Plan) (v : Nat) (i : Int) (s : Cells) :=
  if p = .small then [(v,i,s.r),(v,i+1,s.gap),(v,i+2,s.q)]
  else [(v,i,s.q),(v,i+1,s.r),(v,i+2,s.gap),(v,i+3,s.limit)]

theorem checks (p : Plan) (ptr x d : Ref) (i : Int) (m : Mem) :
    (shape p ptr x d i).accesses m = ordered p (ptr.read m 0) i (scratch p m) := by
  cases p <;> simp [shape,Plan.delta,Code.accesses,ordered,access,scratch,Ref.stable] <;> repeat first | constructor | rfl

theorem interpret (p : Plan) (ptr x d : Ref) (i : Int) (m : Mem) :
    (shape p ptr x d i).holds m ↔
    raw p (x.read m 0) (d.read m 0) (select p m) (scratch p m) := by
  cases p with
  | small =>
    simp [shape,Plan.delta,Code.holds,Insn.holds,Ref.stable,scratch,raw,mark,W,prime]
    rfl
  | quotient c =>
    simp [shape,Plan.delta,Code.holds,Insn.holds,Ref.stable,scratch,raw,mark,
          choose,Plan.cap,and_assoc]
    rfl
  | split c =>
    by_cases flag : m (ap 2) = 0
    · have hf : (ap (-3)).read m 5 = 0 := flag
      simp [shape,Plan.delta,Code.holds,hf,Insn.holds,Ref.stable,scratch,raw,mark,
            choose,Plan.cap,select,flag,and_assoc]
      rfl
    · have hf : (ap (-3)).read m 5 ≠ 0 := flag
      simp [shape,Plan.delta,Code.holds,hf,Insn.holds,Ref.stable,scratch,raw,mark,
            choose,Plan.cap,select,flag,and_assoc]
      rfl

-- Install the normal witness into fresh AP slots only. This keeps all
-- earlier AP and FP references unchanged.
def install (p : Plan) (m : Mem) (s : Cells) (f : Nat) : Mem := fun a =>
  if a.fp || decide (a.off < 0) then m a
  else
    let slots := match p with
    | .small => [s.inc,s.gap,s.prod,s.q,s.r]
    | .quotient _ => [s.inc,s.gap,s.limit,s.prod,s.q,s.r]
    | .split _ => [s.inc,s.gap,f,s.limit,s.prod,s.q,s.r]
    slots[a.off.toNat]?.getD (m a)

theorem preserve (p : Plan) (m : Mem) (s : Cells) (f : Nat)
    (v : Ref) (h : v.fp = true ∨ v.off < 0) :
    v.read (install p m s f) 0 = v.read m 0 := by
  rcases v with ⟨_|_,off⟩ <;> simp at h <;> simp [Ref.read,install, *]

theorem fresh (p : Plan) (m : Mem) (x d : Nat) :
    let f := hint p (x/d)
    let s := expected p x d f
    let mem := install p m s f
    scratch p mem = s ∧ select p mem = f ∧
    (ap (-2)).read mem p.delta = x/d ∧ (ap (-1)).read mem p.delta = x%d := by
  cases p <;> exact ⟨rfl,rfl,rfl,rfl⟩

#print axioms checks
#print axioms interpret
#print axioms fresh
end Dynamic
