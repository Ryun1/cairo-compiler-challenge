-- Independently assemble the checked public entry, first-item
-- specialization and recursive frame using biased signed offsets.
namespace Index.Encode
inductive Shape where
  | short | long | weighted | invoice | dot
  deriving DecidableEq
open Shape

abbrev Words := List Int
abbrev R : Int := 2^128
abbrev H : Int := 2^123 + 17*2^64

def ins (d x y f : Int) : Int :=
  d+32768+65536*(x+32768+65536*(y+32768+65536*f))

def imm (d x flags value : Int) : Words := [ins d x 1 (flags+4), value]
def frame (a : Int) := ins 0 (-1) a 0x480a
def push (a : Int) := ins 0 (-1) a 0x4812
def put := imm 0 (-1) 0x4802
def inc (a b : Int) := imm 0 a 0x4822 b
def check (rc i : Int) := ins (-1) rc i 0x4002
def branch := imm 0 (-1) 0xa02
def jump := imm (-1) (-1) 0x103
def jnz (v k : Int) := imm v (-1) 0x202 k
def call := imm 0 1 0x1100
def ret := ins (-2) (-1) (-1) 0x208b

def choose (s : Shape) (a b c d e : Int) : Int :=
  match s with
  | short => a
  | long => b
  | weighted => c
  | invoice => d
  | dot => e

def base (s : Shape) := choose s (-6) (-6) (-7) (-7) (-8)
def firstGas (s : Shape) := choose s 1370 1370 1570 1670 1970
def loopGas (s : Shape) := choose s 2140 2140 2340 2440 3210

def inputs (s : Shape) (offset : Int) : Words :=
  [frame (base s+offset),frame (base s+offset+1)] ++
  (if s = dot then [frame (base s+offset+2),frame (base s+offset+3)]
   else if s = invoice ∨ s = weighted then [frame (base s+offset+2)] else [])

def panicRet : Words := put 1 ++ [push (-5), push (-5), ret]
def fail (rc n gas target : Int) : Words :=
  call target ++ inc rc n ++ [push gas] ++ panicRet

def publicEntry (s : Shape) : Words :=
  [frame (base s),frame (base s+1)] ++ inputs s 2 ++
  call 19 ++ jnz (-3) 10 ++ [push (-5),push (-5)] ++ put 0 ++ put 0 ++
  [push (-6),ret,push (-5),push (-5)] ++ panicRet

def withdraw (rc amount failJump : Int) : Words :=
  branch 7 ++ inc (rc+1) (R-amount) ++ [check rc 0] ++ jump failJump ++
  imm (rc+1) 0 0x4821 amount ++ [check rc 0]

def nonempty (start miss : Int) :=
  [ins (start+1) 0 start 0x4829] ++ jnz (-1) 4 ++ jump miss

-- The specialization handles the empty input and the first item.
-- The recursive call has index one and carries this exact contribution.
def first (s : Shape) : Words :=
  let rc := base s
  let read := ins 0 (rc+2) 0 0x4802
  let pre : Words := match s with
    | short | long => []
    | weighted => [read]
    | invoice => [read,ins 0 (-1) (-3) 0x4848]
    | dot => [read] ++ nonempty (-4) 16 ++ [ins 0 (-4) 0 0x4802]
  let term := match s with
    | short | long => read
    | weighted => ins 0 (-7) (-3) 0x4848
    | invoice => ins 0 (-7) (-8) 0x4830
    | dot => ins 0 (-10) (-8) 0x4850
  withdraw rc (firstGas s) (choose s 32 32 34 35 51) ++
  nonempty (rc+2) (choose s 13 13 15 16 32) ++ pre ++
  inc rc 1 ++ [push (choose s (-3) (-3) (-4) (-5) (-6))] ++ put 1 ++
  inputs s 2 ++ [term] ++ call (if s = dot then 34 else 24) ++ [ret] ++
  (if s = dot then fail rc 1 (-13) 157 else []) ++
  inc rc 1 ++ imm 0 (-3) 0x4820 (firstGas s+700) ++ put 0 ++ put 0 ++ put 0 ++
  [ret] ++ call (choose s 109 110 112 113 141) ++ inc rc 1 ++ [frame (rc+1)] ++ panicRet

def readAt (rc span n miss : Int) : Words :=
  [ins (span+1) 0 span 0x4829] ++ branch 6 ++
  [ins (rc+2) 0 (-2) 0x4831, check rc n] ++ jump miss ++
  inc (rc+2) 1 ++ [ins (-3) 0 (-1) 0x4830, check rc n,ins 0 span (rc+2) 0x482a]

-- The counter trim and original failure precede the recursive call.
-- Its last argument is the field sum. The preceding two, three or
-- four cells preserve exactly the span(s) and optional scalar.
def recur (s : Shape) : Words :=
  let rc := base s-2
  let n := if s = dot then 3 else 2
  let read := ins 0 (-1) 0 0x4800
  let pre : Words := match s with
    | short | long => []
    | weighted => [read]
    | invoice => [read,ins 0 (-1) (-4) 0x4848]
    | dot => [read] ++ readAt rc (-5) 2 36 ++ [read]
  let term := match s with
    | short | long => ins 0 (-2) 0 0x4800
    | weighted => ins 0 (-2) (-4) 0x4848
    | invoice => ins 0 (-2) (-3) 0x4830
    | dot => ins 0 (-8) (-2) 0x4850
  let gas := choose s (-9) (-9) (-10) (-11) (-16)
  withdraw rc (loopGas s) (choose s 84 85 87 88 111) ++
  readAt rc (rc+3) 1 (choose s 33 33 35 36 59) ++ pre ++
  imm (rc+2) 0 0x4821 (2^32-1) ++ jnz (-1) 12 ++
  fail rc n (gas-7) (choose s 78 79 80 80 96) ++
  [term] ++ inc rc n ++ [push gas] ++ inc (rc+2) 1 ++ inputs s 1 ++
  [ins 0 (-3) (base s) 0x4832] ++ call (choose s (-45) (-45) (-47) (-48) (-61)) ++
  [ret] ++ (if s = dot then fail rc 3 (-19) 62 else [])

-- Two-way split for a u128 accumulator. The second form is the
-- felt252-to-u64 downcast with its under-limit check on the miss.
def project128 (rc : Int) : Words :=
  branch 22 ++ [ins 3 rc 2 0x4802,ins 3 rc 3 0x4802] ++
  imm (-2) 1 0x4840 R ++ [ins (-3) (-3) 1 0x4831] ++
  imm (-3) (-1) 0x4820 (-H) ++ jnz (-4) 6 ++
  imm (-3) (-1) 0x4020 (R-1) ++ jump 4 ++ imm (-3) (-2) 0x4020 (R-H) ++
  [ins (-3) rc 4 0x4002] ++ jnz (-2) 14 ++ imm (-1) (-1) 0x4023 1 ++
  [ins (-3) rc 2 0x4003]

def project64 (rc : Int) : Words :=
  branch 18 ++ imm (-3) 0 0x4821 (2^64) ++ imm 2 0 0x4840 H ++
  [ins (-2) 1 0 0x4830,ins (-1) rc 2 0x4802] ++
  imm 0 (-2) 0x4820 (R-(2*H+1-2^64)) ++ [ins (-1) rc 3 0x4802,ins (-5) rc 4 0x4002] ++
  imm (-5) (-1) 0x4020 (R-1) ++ jnz (-1) 17 ++ imm (-1) (-1) 0x4023 1 ++
  [ins (-3) rc 2 0x4003] ++ inc (-3) (R-2^64) ++ [check rc 3]

def message (s : String) : Nat :=
  s.toList.foldl (fun x c => x*256+c.toNat) 0

def panic (s : String) (next : Int) : Words :=
  put (message s) ++ call next ++ [ret]

def exit (s : Shape) : Words :=
  let rc := base s-2
  (if s = short then project64 rc else project128 rc) ++
  inc rc (if s = short then 4 else 3) ++
  imm 0 (if s = short then -7 else -6) 0x4820 (loopGas s + (if s = short then -110 else 160)) ++
  put 0 ++ [frame (-3),frame (rc+2),ret] ++
  fail rc 5 (if s = short then -20 else -19) (if s = dot then 35 else 30) ++
  call (if s = dot then 15 else 10) ++ inc rc 1 ++ [frame (rc+1)] ++ panicRet ++
  (if s = dot then panic "Index out of bounds" 18 else []) ++
  panic "Out of gas" 13 ++ panic "u32_add Overflow" 8 ++
  panic (if s = short then "u64_add Overflow" else "u128_add Overflow") 3 ++
  imm (-1) (-1) 0x403 1 ++ [ins (-3) (-1) 0 0x4001,push (-1)] ++
  imm 0 (-2) 0x4820 1 ++ [ret]

def bytecode (s : Shape) := publicEntry s ++ first s ++ recur s ++ exit s

def pcs (s : Shape) : List (Nat × Nat) :=
  let a := (publicEntry s).length
  let b := a + (first s).length
  let c := b + (recur s).length
  [(a,1),(b,1),(b+11,1)] ++ (if s = dot then [(b+24,1)] else []) ++
  [(c,1),(c + (if s = short then 4 else 2),1),((bytecode s).length-7,1)]

def hints (s : Shape) : List String :=
  let gas (n i : Int) := s!"%\{ memory[ap + 0] = {n} <= memory[fp + {i}] %}"
  let read := s!"%\{ memory[ap + 0] = memory[fp + {base s}] < memory[ap + -1] %}"
  let project := if s = short then
    ["%{ memory[ap + 0] = (memory[fp + -3] + 0) % PRIME < 18446744073709551616 %}",
    "%{\n(value, scalar) = (memory[ap + -1], 10633823966279327296825105735305134080)\nx = min(value // scalar, 340282366920938463463374607431768211454)\ny = value - x * scalar\nmemory[ap + 0] = x\nmemory[ap + 1] = y\n%}"]
    else ["%{ memory[ap + 0] = memory[fp + -3] < 340282366920938463463374607431768211456 %}",
    "%{ (memory[ap + 3], memory[ap + 4]) = divmod(memory[fp + -3], 340282366920938463463374607431768211456) %}"]
  [gas (firstGas s) (base s+1),gas (loopGas s) (base s-1), read] ++
  (if s = dot then [read] else []) ++ project ++ ["%{ memory[ap + 0] = segments.add() %}"]

-- The arithmetic bounds force the successful exit branch regardless
-- of the hint. Check both small casts and the two-limb split.
theorem projection (bits flag v : Nat) (width : bits=64 ∨ bits=128)
    (hv : v < 2^bits) :
    Checked.Reduction.permits (2^bits) v flag ↔ flag ≠ 0 := by
  have cap : Checked.Reduction.width (2^bits) := by
    unfold Checked.Reduction.width Checked.Reduction.small
    rcases width with rfl|rfl <;> decide
  have small : v < Checked.Reduction.P := by
    rcases width with rfl|rfl <;> exact Nat.lt_trans hv (by decide)
  rw [Checked.Reduction.admissible _ _ _ cap small]
  omega

#print axioms Index.Encode.projection
end Index.Encode
