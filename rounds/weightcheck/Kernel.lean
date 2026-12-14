import Std

namespace Recurrence
abbrev P : Int := 2^251 + 17 * 2^192 + 1

inductive Expr where
  | total | left | right
  | add (x y : Expr)
  | sub (x y : Expr)
  | scale (k : Nat) (x : Expr)
  deriving DecidableEq

def val (t a b : Int) : Expr → Int
  | .total => t
  | .left => a
  | .right => b
  | .add x y => val t a b x + val t a b y
  | .sub x y => val t a b x - val t a b y
  | .scale k x => k * val t a b x

def field (t a b : Int) : Expr → Int
  | .total => t%P
  | .left => a%P
  | .right => b%P
  | .add x y => (field t a b x + field t a b y)%P
  | .sub x y => (field t a b x - field t a b y)%P
  | .scale k x => (k * field t a b x)%P

theorem congruent (t a b : Int) (x : Expr) :
    field t a b x = val t a b x % P := by
  induction x with
  | total | left | right => rfl
  | add x y hx hy =>
    simp only [field,val,hx,hy]
    rw [← Int.add_emod]
  | sub x y hx hy =>
    simp only [field,val,hx,hy]
    rw [← Int.sub_emod]
  | scale k x hx =>
    simp only [field,val,hx]
    rw [Int.mul_emod,Int.emod_emod,← Int.mul_emod]

-- Distinguish all six recursive arguments. AP is a stack of single
-- assignments. No arithmetic instruction may consume a pointer, the
-- withdrawal cell or a branch condition as a data word.
inductive Cell where
  | term (e : Expr)
  | guard | gas | rc | index | suffix | stop
  deriving DecidableEq

inductive Instr where
  | left | right
  | acc (d : Nat)
  | plus (d e : Nat)
  | minus (d e : Nat)
  | times (k : Nat)
  | rc | gas (d : Nat) | index | suffix | stop
  deriving DecidableEq

-- All arithmetic encodings write exactly one AP cell. For subtraction
-- the old cell equals the fresh AP cell plus the subtrahend.
def encode : Instr → List Int
  | .left => [0x480280007ffb8000]
  | .right => [0x480280017ffb8000]
  | .acc d => [0x483280007ffd8000 - d * (2^32)]
  | .plus d e => [0x4830800080008000 - d * (2^16) - e * (2^32)]
  | .minus d e => [0x4830800080008000 - d - e * (2^32)]
  | .times k => [0x484480017fff8000,k]
  | .rc => [0x482680017ff88000,1]
  | .gas d => [0x481280007fff8000 - d * (2^32)]
  | .index => [0x482680017ffa8000,1]
  | .suffix => [0x482680017ffb8000,3]
  | .stop => [0x480a7ffc7fff8000]

def look (s : List Cell) : Nat → Option Cell
  | 0 => none
  | n+1 => s[n]?

def dataAt (s : List Cell) (d : Nat) : Option Expr := do
  let .term e ← look s d | none
  return e

def result (s : List Cell) : Instr → Option Cell
  | .left => some (.term .left)
  | .right => some (.term .right)
  | .acc d => do return .term (.add .total (← dataAt s d))
  | .plus d e => do return .term (.add (← dataAt s d) (← dataAt s e))
  | .minus d e => do return .term (.sub (← dataAt s d) (← dataAt s e))
  | .times k => do
    guard (k ≥ 3 ∧ k ≤ 16)
    return .term (.scale k (← dataAt s 1))
  | .rc => some .rc
  | .gas d => do
    let .gas ← look s d | none
    return .gas
  | .index => some .index
  | .suffix => some .suffix
  | .stop => some .stop

def run (s : List Cell) : List Instr → Option (List Cell)
  | [] => some s
  | i::rest => do run ((← result s i)::s) rest

structure Trace where
  price : Nat
  failure : Nat
  before : List Instr
  after : List Instr

def output (p : Trace) : Option Expr := do
  guard (p.before.length + p.after.length ≤ 40)
  let s ← run [.guard,.gas,.guard] p.before
  let .term v :: .stop :: .suffix :: .index :: .gas :: .rc :: _ ←
    run (.guard::s) p.after | none
  return v

-- Relative PCs measured in words. The first jump takes the successful
-- withdrawal, the second takes the nonempty arm, the last skips over
-- the u32 increment failure. Bind both external edges and the back edge.
def words (p : Trace) : List Int :=
  let pre := p.before.flatMap encode
  let post := p.after.flatMap encode
  let call : Int := 15 + pre.length + 14 + post.length
  [0x0a0680017fff8000,7,0x482680017ff98000,2^128 - (p.price : Int),
   0x400280007ff87fff,0x10780017fff7fff,call+41,
   0x4825800180007ff9,(p.price : Int),0x400280007ff87fff,
   0x48297ffb80007ffc,0x20680017fff7fff,4,0x10780017fff7fff,call-10] ++
  pre ++ [0x4825800180007ffa,4294967295,0x20680017fff7fff,12,
          0x1104800180018000,(p.failure : Int),0x482680017ff88000,1,
          0x48127ff47fff8000 - (p.before.length : Int) * (2^32),
          0x480680017fff8000,1,0x48127ffb7fff8000,
          0x48127ffb7fff8000,0x208b7fff7fff7ffe] ++
  post ++ [0x1104800180018000,-call,0x208b7fff7fff7ffe]

-- Independent source recurrence for the netN members of batches.cairo.
def original (a b t : Int) : Nat → Int
  | 0 => t
  | n+1 => original a b t n + (match n%4 with
                              | 0 => a
                              | 1 => -b
                              | 2 => a
                              | _ => b)

#print axioms congruent
end Recurrence
