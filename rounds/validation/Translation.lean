namespace Checked.Translation

inductive Kind where | add | sub | mul
  deriving DecidableEq

-- Each endpoint is inclusive. Subtraction is admitted only when the
-- smallest possible difference is nonnegative.
structure Spec where
  op : Kind
  a : Bounds
  b : Bounds
  out : Bounds

def Spec.valid (s : Spec) : Bool :=
  let a := s.a
  let b := s.b
  let z := s.out
  decide (a.lo ≤ a.hi ∧ b.lo ≤ b.hi ∧ a.hi < 2^128 ∧ b.hi < 2^128 ∧ z.hi < 2^128) &&
  match s.op with
  | .add => decide (a.lo + b.lo = z.lo ∧ a.hi + b.hi = z.hi)
  | .sub => decide (z.lo + b.hi = a.lo ∧ z.hi + b.lo = a.hi)
  | .mul => decide (a.lo * b.lo = z.lo ∧ a.hi * b.hi = z.hi)

def integer (op : Kind) (x y : Nat) : Nat :=
  match op with
  | .add => x + y
  | .sub => x - y
  | .mul => x * y

-- The subtraction instruction is an assertion in the opposite direction.
def field (op : Kind) (x y z : Nat) : Prop :=
  match op with
  | .add => z = (x+y)%prime
  | .sub => x = (z+y)%prime
  | .mul => z = (x*y)%prime

theorem arithmetic (s : Spec) (ok : s.valid) (x y : Nat)
    (hx : inRange x s.a) (hy : inRange y s.b) :
    inRange (integer s.op x y) s.out ∧ integer s.op x y < 2^128 ∧
    (s.op = .sub → y ≤ x) ∧
    (∀ z, z < prime → (field s.op x y z ↔ z = integer s.op x y)) := by
  have hp : 2^129 < prime := by decide
  rcases s with ⟨op,a,b,out⟩
  cases op <;> simp only [Spec.valid, Bool.and_eq_true, decide_eq_true_eq,
    integer, field, inRange] at *
  · refine ⟨by omega,by omega,by simp,?_⟩
    intro z _
    rw [Nat.mod_eq_of_lt (by omega)]
  · refine ⟨by omega,by omega,by intros; omega,?_⟩
    intro z hz
    by_cases h : z + y < prime
    · rw [Nat.mod_eq_of_lt h]
      omega
    · rw [Nat.mod_eq_sub_mod (by omega : prime ≤ z+y),
          Nat.mod_eq_of_lt (by omega : z+y-prime < prime)]
      omega
  · have lo := Nat.mul_le_mul hx.1 hy.1
    have hi := Nat.mul_le_mul hx.2 hy.2
    rw [ok.2.1] at lo
    rw [ok.2.2] at hi
    refine ⟨⟨lo,hi⟩,by omega,by simp,?_⟩
    intro z _
    rw [Nat.mod_eq_of_lt (by omega)]

-- Register references are relative to the arithmetic producer unless
-- explicitly moved to a later ap. The frame pointer stays fixed.
structure Ref where
  fp : Bool
  off : Int
  deriving DecidableEq

inductive Arg where
  | cell (a : Ref)
  | imm (n : Nat)
  deriving DecidableEq

structure Expr where
  op : Kind
  lhs : Ref
  rhs : Arg
  deriving DecidableEq

def Ref.move (a : Ref) (k : Nat) : Ref :=
  if a.fp then a else ⟨false, a.off - k⟩

def Arg.move (a : Arg) (k : Nat) : Arg :=
  match a with
  | .imm n => .imm n
  | .cell r => .cell (r.move k)

def Expr.move (e : Expr) (k : Nat) : Expr :=
  ⟨e.op, e.lhs.move k, e.rhs.move k⟩

abbrev Mem := Ref → Nat

def Ref.read (a : Ref) (m : Mem) (k : Nat) : Nat :=
  m (if a.fp then a else ⟨false,a.off+k⟩)

def Arg.read (v : Arg) (m : Mem) (k : Nat) : Nat :=
  match v with
  | .cell r => r.read m k
  | .imm n => n

theorem Ref.stable (a : Ref) (m : Mem) (k : Nat) :
    (a.move k).read m k = a.read m 0 := by
  rcases a with ⟨_|_,off⟩ <;> simp [Ref.move, Ref.read]

theorem Arg.stable (a : Arg) (m : Mem) (k : Nat) :
    (a.move k).read m k = a.read m 0 := by
  cases a <;> simp [Arg.move, Arg.read, Ref.stable]

-- Decoder for a regular Stone assert_eq. Check the entire flag field,
-- including opcode extensions, branch mode, ap update and reserved bits.
structure Insn where
  dst : Ref
  a : Ref
  b : Arg
  mul : Bool
  inc : Bool
  deriving DecidableEq

def offset (w : Nat) : Int := ((w%65536 : Nat) : Int) - 32768

def decode (words : List Nat) : Option Insn := do
  let w :: more := words | none
  let flags := w / 2^48
  let dst := flags.testBit 0
  let a := flags.testBit 1
  let mul := flags.testBit 6
  let inc := flags.testBit 11
  let o := offset (w / 2^32)
  let (src, b) ← match (flags / 4) % 8, more with
    | 1, [v] => do
      guard (o = 1 ∧ v < prime)
      pure (4,Arg.imm v)
    | 2, [] => some (8,Arg.cell ⟨true,o⟩)
    | 4, [] => some (16,Arg.cell ⟨false,o⟩)
    | _, _ => none
  guard (flags = 16384 + inc.toNat * 2048 + (if mul then 64 else 32) +
         src + 2*a.toNat + dst.toNat)
  return ⟨⟨dst,offset w⟩,⟨a,offset (w / 65536)⟩,b,mul,inc⟩

def Insn.holds (i : Insn) (m : Mem) (k : Nat) : Prop :=
  let x := i.a.read m k
  let y := i.b.read m k
  i.dst.read m k = (if i.mul then x*y else x+y) % prime

structure Store where
  dst : Ref
  skip : Nat
  words : List Nat

def expected (e : Expr) (dst : Ref) : Insn :=
  match e.op with
  | .add => ⟨dst,e.lhs,e.rhs,false,!dst.fp⟩
  | .mul => ⟨dst,e.lhs,e.rhs,true,!dst.fp⟩
  | .sub => ⟨e.lhs,dst,e.rhs,false,!dst.fp⟩

structure Site where
  spec : Spec
  lhs : Ref
  rhs : Arg
  produced : Expr
  delta : Nat
  consumed : Expr
  store : Option Store

def Site.expr (s : Site) : Expr := ⟨s.spec.op,s.lhs,s.rhs⟩

def Site.valid (s : Site) : Bool :=
  s.spec.valid && decide (s.produced = s.expr ∧ s.consumed = s.expr.move s.delta) &&
  match s.store with
  | none => true
  | some w =>
    decide ((if w.dst.fp then w.skip = 0 else w.dst.off = 0) ∧
            decode w.words = some (expected (s.expr.move (s.delta+w.skip)) w.dst))

def result (s : Site) (m : Mem) := integer s.spec.op (s.lhs.read m 0) (s.rhs.read m 0)

theorem sound (s : Site) (ok : s.valid) (m : Mem)
    (hx : inRange (s.lhs.read m 0) s.spec.a) (hy : inRange (s.rhs.read m 0) s.spec.b) :
    inRange (result s m) s.spec.out ∧ result s m < 2^128 ∧
    (s.spec.op = .sub → s.rhs.read m 0 ≤ s.lhs.read m 0) ∧
    s.produced = s.expr ∧
    integer s.consumed.op (s.consumed.lhs.read m s.delta) (s.consumed.rhs.read m s.delta)
      = result s m ∧
    ∀ w, s.store = some w → ∃ i, decode w.words = some i ∧ i.inc = !w.dst.fp ∧
      let k := s.delta+w.skip
      w.dst.read m k < prime → (i.holds m k ↔ w.dst.read m k = result s m) := by
  simp only [Site.valid,Bool.and_eq_true,decide_eq_true_eq] at ok
  obtain ⟨⟨cert,hp,hc⟩,tail⟩ := ok
  obtain ⟨bounds,small,sub,eq⟩ := arithmetic s.spec cert _ _ hx hy
  refine ⟨bounds,small,sub,hp,?_,?_⟩
  · rw [hc]
    simp [Site.expr,Expr.move,Ref.stable,Arg.stable,result]
  intro w hw
  rw [hw] at tail
  simp only [decide_eq_true_eq] at tail
  refine ⟨_,tail.2,?_,?_⟩
  · cases ho : s.spec.op <;> simp [expected,Site.expr,Expr.move,ho]
  intro k hz
  have he := eq _ hz
  dsimp only [k] at he ⊢
  cases ho : s.spec.op <;>
    simp only [Site.expr,Expr.move,ho,expected,Insn.holds,Ref.stable,Arg.stable,
      Bool.false_eq_true, ↓reduceIte,field,result] at he ⊢ <;> exact he

theorem product (s : Site) (ok : s.valid) (hop : s.spec.op = .mul) (m : Mem)
    (hx : inRange (s.lhs.read m 0) s.spec.a) (hy : inRange (s.rhs.read m 0) s.spec.b)
    (hi lo : Nat) :
    Guarantee.original (s.lhs.read m 0) (s.rhs.read m 0) hi lo ↔ hi = 0 ∧ lo = result s m := by
  have small := (sound s ok m hx hy).2.1
  simp only [Site.valid,Spec.valid,Bool.and_eq_true,decide_eq_true_eq] at ok
  have width : s.spec.a.hi < 2^128 := ok.1.1.1.2.2.1
  simp only [result,hop,integer] at small ⊢
  rw [Guarantee.original_iff, Guarantee.eliminate _ _ _ _ (Nat.lt_of_le_of_lt hx.2 width) small,
      Nat.mod_eq_of_lt (Nat.lt_trans small (by decide : 2^128 < prime))]

-- A widening is erased. Cell names are opaque here, so the theorem also
-- handles double dereferences and expressions with arbitrary semantics.
def widen (a b : Bounds) (x y : String) : Bool :=
  decide (b.lo ≤ a.lo ∧ a.lo ≤ a.hi ∧ a.hi ≤ b.hi ∧ b.hi < prime ∧ x = y)

theorem widen_sound (a b : Bounds) (x y : String) (ok : widen a b x y)
    (read : String → Nat) (hx : inRange (read x) a) :
    read y = read x ∧ inRange (read y) b ∧ read y < prime := by
  simp only [widen, decide_eq_true_eq] at ok
  obtain ⟨lo,_,hi,fieldBound,rfl⟩ := ok
  unfold inRange at *
  omega

#print axioms widen_sound
#print axioms sound
#print axioms product
end Checked.Translation
