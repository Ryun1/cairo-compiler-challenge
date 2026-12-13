namespace Checked.DivMod
open Translation

abbrev W : Nat := 2^128

-- The two shift constraints are independent. In particular, shifted < W
-- alone does not preclude a wrap when r is an arbitrary field witness.
def constraints (x d q r shifted prod : Nat) : Prop :=
  r < W ∧ shifted = (r+(W-d))%prime ∧ shifted < W ∧ q < W ∧
  prod = (q*d)%prime ∧ x = (prod+r)%prime

theorem unique (x d q r shifted prod : Nat)
    (hd : 0 < d) (size : d ≤ W) (limit : W*d + W < prime) (hx : x < W) :
    constraints x d q r shifted prod ↔
    q = x/d ∧ r = x%d ∧ shifted = r+(W-d) ∧ prod = q*d := by
  have hp : 2*W < prime := by decide
  constructor
  · rintro ⟨hr,hs,hs',hq,hm,he⟩
    have h := Nat.mul_lt_mul_of_pos_right hq hd
    rw [Nat.mod_eq_of_lt (by omega)] at hm hs he
    have div : x/d = q ∧ x%d = r := (Nat.div_mod_unique hd).mpr (by
      rw [Nat.mul_comm d q]
      omega)
    exact ⟨div.1.symm,div.2.symm,hs,hm⟩
  · rintro ⟨rfl,rfl,rfl,rfl⟩
    have hr := Nat.mod_lt x hd
    have hq := Nat.div_le_self x d
    have h := Nat.div_add_mod x d
    rw [Nat.mul_comm] at h
    unfold constraints
    rw [Nat.mod_eq_of_lt (by omega : x%d+(W-d) < prime),
        Nat.mod_eq_of_lt (by omega : x/d*d < prime), h, Nat.mod_eq_of_lt (by omega : x < prime)]
    omega

-- Decode regular assert_eq with double dereference, the form used to
-- consume a range-check cell. No other opcode, flags or extension bits.
structure Check where
  dst : Ref
  base : Ref
  index : Int
  deriving DecidableEq

def rcDecode (w : Nat) : Option Check := do
  let flags := w / 2^48
  let fp := flags.testBit 1
  guard (flags = 16384 + 2048 + 2*fp.toNat)
  return ⟨⟨false,offset w⟩,⟨fp,offset (w / 65536)⟩,offset (w / 2^32)⟩

structure Code where
  rem : Check
  shift : Insn
  shifted : Check
  quotient : Check
  multiply : Insn
  reconstruct : Insn
  deriving DecidableEq

def parse : List Nat → Option Code
  | [a,b,c,d,e,f,g,h] => do
    return ⟨← rcDecode a, ← decode [b,c], ← rcDecode d, ← rcDecode e,
            ← decode [f,g], ← decode [h]⟩
  | _ => none

def ap (n : Int) : Ref := ⟨false,n⟩

def template (x ptr : Ref) (idx : Int) (d : Nat) : Code :=
  ⟨⟨ap 1,ptr,idx⟩,
   ⟨ap 1,ap 0,.imm (W-d),false,true⟩,
   ⟨ap 0,ptr.move 2,idx+1⟩,
   ⟨ap (-3),ptr.move 3,idx+2⟩,
   ⟨ap (-1),ap (-4),.imm d,true,false⟩,
   ⟨x.move 4,ap (-1),.cell (ap (-3)),false,false⟩⟩

-- For fresh range-check cells, project out the builtin witness values.
-- The equality with the addressed cell is satisfiable exactly for a
-- value in [0,W). Their successive addresses are checked by template.
def Code.holds (c : Code) (m : Mem) : Prop :=
  c.rem.dst.read m 0 < W ∧ c.shift.holds m 1 ∧
  c.shifted.dst.read m 2 < W ∧ c.quotient.dst.read m 3 < W ∧
  c.multiply.holds m 4 ∧ c.reconstruct.holds m 4

theorem interpret (x ptr : Ref) (idx : Int) (d : Nat) (m : Mem) :
    (template x ptr idx d).holds m ↔
    constraints (x.read m 0) d (m (ap 0)) (m (ap 1)) (m (ap 2)) (m (ap 3)) := by
  unfold Code.holds template Insn.holds
  simp only [Ref.stable]
  rfl

structure Info where
  input : Bounds
  divisor : Bounds
  quotient : Bounds
  remainder : Bounds
  d : Nat

def Info.valid (t : Info) : Bool :=
  decide (t.input.lo ≤ t.input.hi ∧ t.input.hi < W ∧
    t.divisor.lo = t.d ∧ t.divisor.hi = t.d ∧
    0 < t.d ∧ t.d ≤ W ∧ W*t.d + W < prime ∧
    t.quotient.lo = t.input.lo / t.d ∧ t.quotient.hi = t.input.hi / t.d ∧
    t.remainder.lo = 0 ∧ t.remainder.hi = t.d-1)

structure Hint where
  pc : Nat
  lhs : Ref
  rhs : Nat
  q : Ref
  r : Ref
  deriving DecidableEq

structure Site where
  info : Info
  ptr : Ref
  idx : Int
  x : Ref
  outputPtr : Ref
  outputIdx : Int
  q : Ref
  r : Ref
  delta : Nat
  pc : Nat
  hint : Hint
  words : List Nat

def Site.valid (s : Site) : Bool :=
  s.info.valid && decide (
    (s.x.fp = true ∨ s.x.off < 0) ∧ (s.ptr.fp = true ∨ s.ptr.off < 0) ∧
    s.outputPtr = s.ptr.move 4 ∧ s.outputIdx = s.idx+3 ∧
    s.q = ap (-4) ∧ s.r = ap (-3) ∧ s.delta = 4 ∧
    s.hint = ⟨s.pc,s.x,s.info.d,ap 0,ap 1⟩ ∧
    parse s.words = some (template s.x s.ptr s.idx s.info.d))

theorem outputs (t : Info) (ok : t.valid) (x : Nat) (hx : inRange x t.input) :
    inRange (x/t.d) t.quotient ∧ inRange (x%t.d) t.remainder := by
  simp only [Info.valid,decide_eq_true_eq] at ok
  obtain ⟨_,_,_,_,hd,_,_,a,b,c,e⟩ := ok
  have hr := Nat.mod_lt x hd
  unfold inRange
  rw [a,b,c,e]
  exact ⟨⟨Nat.div_le_div_right hx.1,Nat.div_le_div_right hx.2⟩,by omega⟩

-- No assumption about the hint output. This checks both outputs, both
-- intermediates, the result intervals and the builtin pointer update.
theorem sound (s : Site) (ok : s.valid) (m : Mem)
    (hx : inRange (s.x.read m 0) s.info.input) :
    let x := s.x.read m 0
    let q := s.q.read m s.delta
    let r := s.r.read m s.delta
    s.outputPtr.read m s.delta = s.ptr.read m 0 ∧ s.outputIdx = s.idx+3 ∧
    ∃ code, parse s.words = some code ∧
      (code.holds m ↔ q = x/s.info.d ∧ r = x%s.info.d ∧
        m (ap 2) = r+(W-s.info.d) ∧ m (ap 3) = q*s.info.d) ∧
      (code.holds m → inRange q s.info.quotient ∧ inRange r s.info.remainder) := by
  simp only [Site.valid, Bool.and_eq_true, decide_eq_true_eq] at ok
  obtain ⟨ht,_,_,hp,hi,hq,hr,ha,_,hc⟩ := ok
  have ranges := outputs _ ht _ hx
  simp only [Info.valid,decide_eq_true_eq] at ht
  obtain ⟨_,hmax,_,_,hd,sz,lim,_⟩ := ht
  dsimp only
  rw [hp,ha,Ref.stable,hq,hr]
  refine ⟨rfl,hi,_,hc,?_⟩
  rw [interpret,unique _ _ _ _ _ _ hd sz lim (Nat.lt_of_le_of_lt hx.2 hmax)]
  refine ⟨Iff.rfl,?_⟩
  rintro ⟨a,b,_⟩
  rw [← a,← b] at ranges
  exact ranges

#print axioms unique
#print axioms interpret
#print axioms sound
end Checked.DivMod

namespace Checked.DivMod

-- Project out the intermediates to test each guard independently.
-- For the same divisor 2, all three range checks are necessary when
-- the only linking equation is the field reconstruction.
def weak (x q r : Nat) := x = ((q*2)%prime+r)%prime
def shiftedOK (r : Nat) := (r+(W-2))%prime < W

theorem without_q :
    let q := (prime+1)/2
    q < prime ∧ 0 < W ∧ shiftedOK 0 ∧ weak 1 q 0 ∧ q ≠ 1/2 := by
  unfold weak shiftedOK
  decide +kernel

theorem without_r :
    let r := prime-2
    r < prime ∧ 1 < W ∧ shiftedOK r ∧ weak 0 1 r ∧ r ≠ 0%2 := by
  unfold weak shiftedOK
  decide +kernel

theorem without_shift :
    2 < W ∧ 0 < W ∧ weak 2 0 2 ∧ 0 ≠ (2/2 : Nat) := by
  unfold weak
  decide +kernel

-- A large divisor can wrap even when every individual witness is small.
-- Keep the product safety condition even if all type endpoints fit.
theorem without_limit :
    let d := 2^124
    let q := prime/d
    let r := prime%d
    d ≤ W ∧ 0 < d ∧ q ≠ 0/d ∧ constraints 0 d q r (r+(W-d)) (q*d) := by
  unfold constraints
  decide +kernel

#print axioms without_q
#print axioms without_r
#print axioms without_shift
#print axioms without_limit
end Checked.DivMod
