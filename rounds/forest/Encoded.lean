namespace Checked.DivMod
open Translation

structure Both where
  shift : Insn
  shifted : Check
  multiply : Insn
  reconstruct : Insn
  deriving DecidableEq

def parseBoth : List Nat → Option Both
  | [a,b,c,d,e,f] => do
    return ⟨← decode [a,b], ← rcDecode c, ← decode [d,e], ← decode [f]⟩
  | _ => none

def bothTemplate (x ptr : Ref) (idx : Int) (d : Nat) : Both :=
  ⟨⟨ap 2,ap 1,.imm (W-d),false,true⟩, ⟨ap 1,ptr.move 1,idx⟩,
   ⟨ap 1,ap (-2),.imm d,true,true⟩,
   ⟨x.move 3,ap 0,.cell (ap (-2)),false,true⟩⟩

def Both.holds (c : Both) (m : Mem) : Prop :=
  c.shift.holds m 0 ∧ c.shifted.dst.read m 1 < W ∧
  c.multiply.holds m 2 ∧ c.reconstruct.holds m 3

def Site.bothValid (s : Site) : Bool :=
  s.info.valid && decide (
    (s.x.fp = true ∨ s.x.off < 0) ∧ (s.ptr.fp = true ∨ s.ptr.off < 0) ∧
    s.outputPtr = s.ptr.move 4 ∧ s.outputIdx = s.idx+1 ∧
    s.q = ap (-4) ∧ s.r = ap (-3) ∧ s.delta = 4 ∧
    s.hint = ⟨s.pc,s.x,s.info.d,ap 0,ap 1⟩ ∧
    parseBoth s.words = some (bothTemplate s.x s.ptr s.idx s.info.d))

def witness (d : Nat) (m : Mem) : Forest.Witness :=
  ⟨d,m (ap 0),m (ap 1),m (ap 2),m (ap 3)⟩

theorem both_correct (s : Site) (check : s.bothValid) (m : Mem)
    (l r : Forest.Tree) (ok : Forest.safe (.split (witness s.info.d m) l r))
    (hx : s.x.read m 0 < W) :
    s.outputPtr.read m s.delta = s.ptr.read m 0 ∧ s.outputIdx = s.idx+1 ∧
    ∃ code, parseBoth s.words = some code ∧
      (code.holds m ∧ Forest.accept false (s.q.read m s.delta) l ∧
       Forest.accept false (s.r.read m s.delta) r ↔
       Forest.accept true (s.x.read m 0) (.split (witness s.info.d m) l r)) := by
  simp only [Site.bothValid,Bool.and_eq_true,decide_eq_true_eq] at check
  obtain ⟨_,_,_,hp,hi,hq,hr,ha,_,hc⟩ := check
  rw [hp,ha,Ref.stable,hq,hr]
  refine ⟨rfl,hi,_,hc,?_⟩
  rw [← Forest.equivalence _ _ ok hx,Forest.accept]
  simp only [bothTemplate,Both.holds,Insn.holds,Ref.stable,witness,Bool.false_eq_true,
    false_implies,true_and, and_assoc]
  rfl

-- The two children start four and eight AP cells later. They must read
-- the actual q and r and consume consecutive range check cells.
def forkValid (p l r : Site) : Bool :=
  p.bothValid && l.valid && r.valid && decide (
    l.pc = p.pc+p.words.length ∧ r.pc = l.pc+l.words.length ∧
    l.ptr = p.outputPtr ∧ l.idx = p.outputIdx ∧
    r.ptr = l.outputPtr ∧ r.idx = l.outputIdx ∧
    l.x = p.q ∧ r.x = p.r.move 4 ∧
    p.info.quotient.lo = l.info.input.lo ∧ p.info.quotient.hi = l.info.input.hi ∧
    p.info.remainder.lo = r.info.input.lo ∧ p.info.remainder.hi = r.info.input.hi ∧
    W*l.info.d*p.info.d ≤ Forest.M ∧ W*r.info.d ≤ Forest.M)

#print axioms both_correct
end Checked.DivMod
