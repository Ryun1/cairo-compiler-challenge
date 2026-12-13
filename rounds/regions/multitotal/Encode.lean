-- Complete signed instruction and hint encodings for multi-slot totals.
-- Share the existing independent Cairo instruction encoder.
namespace Collective.Encode
open Index.Encode

inductive Shape where
  | movements | moments | revenue | covariance | inventory | risk | positions
  deriving DecidableEq
open Shape
variable (s : Shape)

def pick {α : Type} (a b c d e f g : α) : α :=
  match s with
  | movements => a
  | moments => b
  | revenue => c
  | covariance => d
  | inventory => e
  | risk => f
  | positions => g

def n : Nat := pick s 2 2 2 5 3 3 2
def count : Int := n s
def initial : Int := if s = risk then -8 else -6
def rc : Int := initial s - count s - 1
def firstCharge : Int := pick s 1470 1570 1670 1970 2440 2170 1470
def loopCharge : Int := pick s 2050 2050 2050 3430 2590 2690 2250

def zeros (k : Nat) : Words := (List.replicate k (put 0)).flatten
def twice (x : Int) : Words := [push x,push x]
def read (x k : Int) := ins 0 x k 0x4802
def pair (x : Int) := [read x 0,read x 1]
def refund (x k : Int) := imm 0 x 0x4820 k
def advance (x k : Int) := inc x k ++ [frame (x+1)]
def mul (x y : Int) := ins 0 x y 0x4850
def add (x y : Int) := ins 0 x y 0x4832
def err := put 1 ++ zeros (n s-1) ++ twice (-4-count s) ++ [ret]
def fault (c hops gas target : Int) := call target ++ inc c hops ++ [push gas] ++ err s
def emptyGas (c offset : Int) := call offset ++ inc c 1 ++ [frame (c+1)] ++ err s

def entry : Words :=
  let k := count s
  let a := -(4+k)
  let args := (if s = risk then [frame (-8),frame (-7)] else []) ++
    [frame (-6),frame (-5),frame (-4),frame (-3)]
  args ++ call (12+3*k) ++ jnz (-(k+2)) (7+k) ++
  twice a ++ put 0 ++ List.replicate (n s) (push a) ++ [ret] ++
  twice a ++ put 1 ++ zeros (n s-2) ++ twice (a+1) ++ [ret]

-- The initial debit still runs its original signed overflow check.
def firstDebit :=
  put 0 ++ [mul (-3) (-2),ins (-2) 0 (-1) 0x4830] ++
  branch 14 ++ branch 7 ++ refund (-3) (3*2^127) ++ [check (-6) 1] ++
  jump 24 ++ imm (-3) 0 0x4820 (2^127) ++ [check (-6) 1] ++
  jump 33 ++ refund (-2) (2^127) ++ [check (-6) 1]

def firstRead : Words :=
  match s with
  | positions | movements => []
  | moments => [read (-4) 0]
  | revenue | covariance => pair (-4)
  | inventory => pair (-4) ++ firstDebit
  | risk => [read (-6) 0] ++ nonempty (-4) 20 ++ [read (-4) 0]

def firstArgs : Words :=
  match s with
  | positions | movements => advance (-4) 2 ++ pair (-4)
  | moments => advance (-4) 1 ++ [push (-6),mul (-7) (-7)]
  | revenue => advance (-4) 2 ++ [push (-7),mul (-8) (-7)]
  | covariance => advance (-4) 2 ++ twice (-7) ++
    [mul (-9) (-9),mul (-9) (-9),mul (-11) (-10)]
  | inventory => advance (-4) 2 ++ twice (-12) ++ [push (-10)]
  | risk => advance (-6) 1 ++ [push (-8)] ++ advance (-4) 1 ++
    [push (-9),mul (-12) (-10)]

def firstStep : Words :=
  let c := initial s
  let gas := pick s (-3) (-4) (-5) (-5) (-10) (-6) (-3)
  let failJump := pick s 36 37 38 47 90 63 36
  let miss := pick s 15 16 17 20 67 40 15
  let offset := pick s 28 28 28 40 60 46 28
  let extra := match s with
    | inventory => fault s c 2 (-19) 242 ++ fault s c 2 (-19) 233
    | risk => fault s c 1 (-13) 252
    | _ => []
  withdraw c (firstCharge s) failJump ++ nonempty (c+2) miss ++ firstRead s ++
  inc c (if s=inventory then 2 else 1) ++ [push gas] ++ put 1 ++ firstArgs s ++
  call offset ++ [ret] ++ extra ++ inc c 1 ++ refund (-3) (firstCharge s + 700) ++
  zeros (n s+2) ++ [ret] ++ emptyGas s c (pick s 153 150 151 309 209 228 145)

def loopRead : Words :=
  match s with
  | positions | movements => []
  | moments => [read (-6) 0]
  | revenue => pair (-6)
  | covariance => pair (-9)
  | inventory => pair (-7)
  | risk => [read (-9) 0] ++ nonempty (-6) 40 ++ [read (-6) 0]

def terms : Words :=
  match s with
  | positions | movements => pair (-6)
  | moments => [mul (-2) (-2)]
  | revenue | inventory => [mul (-3) (-2)]
  | covariance => [mul (-3) (-3),mul (-3) (-3),mul (-5) (-4)]
  | risk => [mul (-4) (-2)]

-- Arithmetic and recursive frame slots, including the separate
-- credit and debit directions and the interleaved cursors of risk.
def recurArgs : Words :=
  match s with
  | positions | movements => advance (-6) 2 ++ [add (-4) (-7),add (-3) (-7)]
  | moments => advance (-6) 1 ++ [add (-4) (-8),add (-3) (-7)]
  | revenue => advance (-6) 2 ++ [add (-4) (-9),add (-3) (-7)]
  | covariance => advance (-9) 2 ++
      [add (-7) (-11),add (-6) (-11),add (-5) (-10),add (-4) (-10),add (-3) (-10)]
  | inventory => advance (-7) 2 ++ [add (-5) (-9),add (-4) (-9),ins (-3) 0 (-8) 0x4831]
  | risk => advance (-9) 1 ++ [add (-7) (-10)] ++ advance (-6) 1 ++
      [add (-4) (-11),add (-3) (-10)]

def loopStep : Words :=
  let c := rc s
  let gas := pick s (-12) (-13) (-14) (-14) (-14) (-15) (-12)
  let out := pick s 124 121 122 268 166 190 116
  let exhausted := pick s 34 34 35 46 38 60 34
  let tick := pick s 127 123 123 275 179 193 119
  let back := pick s (-44) (-44) (-45) (-56) (-48) (-56) (-44)
  let amount := pick s 180 180 80 960 520 220 380
  let gasSlot := pick s (-6) (-6) (-7) (-9) (-7) (-8) (-6)
  withdraw c (loopCharge s) out ++ nonempty (c+3) exhausted ++ loopRead s ++
  imm (c+2) 0 0x4821 (2^32-1) ++ jnz (-1) (10+2*count s) ++
  fault s c 1 gas tick ++ terms s ++ inc c 1 ++ refund gasSlot amount ++
  inc (c+2) 1 ++ recurArgs s ++ call back ++ [ret] ++
  (if s=risk then fault s c 1 (-13) 150 else [])

inductive Kind where
  | signed64 | signed128 | unsigned64 | unsigned128
  deriving DecidableEq
open Kind

structure Cast where
  kind : Kind
  input : Int
  start : Int
  miss : Int

def projections : List Cast :=
  match s with
  | movements => [⟨signed64,-4,1,56⟩,⟨signed64,-3,3,20⟩]
  | moments => [⟨signed64,-4,1,53⟩,⟨signed128,-3,3,17⟩]
  | revenue => [⟨unsigned64,-4,1,53⟩,⟨unsigned128,-3,3,15⟩]
  | covariance => [⟨signed64,-7,1,182⟩,⟨signed64,-6,3,140⟩,⟨signed128,-5,5,98⟩,
                   ⟨signed128,-4,6,59⟩,⟨signed128,-3,7,20⟩]
  | inventory => [⟨unsigned64,-5,1,92⟩,⟨signed64,-4,3,56⟩,⟨signed128,-3,5,18⟩]
  | risk => [⟨signed64,-7,1,94⟩,⟨signed64,-4,3,56⟩,⟨signed128,-3,5,18⟩]
  | positions => [⟨unsigned64,-4,1,45⟩,⟨unsigned64,-3,3,18⟩]

def split128 (c : Int) (p : Cast) :=
  branch 22 ++ [ins 3 c p.start 0x4802,ins 3 c (p.start+1) 0x4802] ++
  imm (-2) 1 0x4840 R ++ [ins p.input (-3) 1 0x4831] ++
  imm (-3) (-1) 0x4820 (-H) ++ jnz (-4) 6 ++
  imm (-3) (-1) 0x4020 (R-1) ++ jump 4 ++ imm (-3) (-2) 0x4020 (R-H) ++
  [ins (-3) c (p.start+2) 0x4002] ++ jnz (-2) p.miss ++ imm (-1) (-1) 0x4023 1 ++
  [ins p.input c p.start 0x4003]

def adjustment (p : Cast) : Int :=
  match p.kind with
  | signed64 => 2^63
  | signed128 => 2^127
  | _ => 0

def capacity (p : Cast) : Int :=
  if p.kind=unsigned64 ∨ p.kind=signed64 then 2^64 else 2^128

def multiplier (p : Cast) := if p.kind=signed128 then H-1 else H

def project (c : Int) (p : Cast) : Words :=
  let a := adjustment p
  let limit := capacity p
  let b := if p.kind=signed128 then 2*(H-1)+1 else 2*H+1-2^64
  let good := if p.kind=unsigned64 then [ins p.input c p.start 0x4003]
              else inc p.input a ++ [check c p.start]
  if p.kind=unsigned128 then split128 c p else
    branch 18 ++ imm p.input 0 0x4821 (limit-a) ++ imm 2 0 0x4840 (multiplier p) ++
    [ins (-2) 1 0 0x4830,ins (-1) c p.start 0x4802] ++
    refund (-2) (R-b) ++ [ins (-1) c (p.start+1) 0x4802,ins (-5) c (p.start+2) 0x4002] ++
    imm (-5) (-1) 0x4020 (R-1) ++ jnz (-1) p.miss ++ imm (-1) (-1) 0x4023 1 ++ good ++
    (if limit=R then [] else inc p.input (R-limit+a) ++ [check c (p.start+1)])

def faults : Words :=
  let c := rc s
  let one := fault s c
  match s with
  | movements => one 6 (-21) 46 ++ one 4 (-18) 34
  | moments => one 6 (-21) 46 ++ one 4 (-18) 39
  | revenue => one 6 (-19) 46 ++ one 4 (-18) 39
  | covariance => one 10 (-28) 118 ++ one 9 (-26) 100 ++ one 8 (-24) 82 ++
      one 6 (-21) 69 ++ one 4 (-18) 51
  | inventory => one 8 (-23) 56 ++ one 6 (-20) 62 ++ one 4 (-18) 53
  | risk => one 8 (-24) 71 ++ one 6 (-21) 62 ++ one 4 (-18) 48
  | positions => inc c 6 ++ [push (-12)] ++ jump 6 ++ inc c 4 ++ refund (-10) 640 ++
      call 33 ++ twice (-10) ++ err s

def errors : Words :=
  let top := panic "Out of gas"
  let tick := panic "u32_add Overflow"
  let small := panic "i64_add Underflow"
  let big := panic "i128_add Underflow"
  let high := panic "u64_add Overflow"
  match s with
  | movements => top 13 ++ tick 8 ++ small 3
  | moments | covariance => top 18 ++ tick 13 ++ big 8 ++ small 3
  | revenue => top 18 ++ tick 13 ++ panic "u128_add Overflow" 8 ++ high 3
  | inventory => panic "i128_sub Underflow" 28 ++ panic "i128_sub Overflow" 23 ++
      top 18 ++ tick 13 ++ small 8 ++ high 3
  | risk => panic "Index out of bounds" 23 ++ top 18 ++ tick 13 ++ big 8 ++ small 3
  | positions => top 13 ++ tick 8 ++ high 3

def finish : Words :=
  let c := rc s
  let used := pick s 5 4 4 8 6 6 5
  let charge := pick s 1470 1740 1940 1740 1740 1740 1870
  let atGas := pick s (-9) (-8) (-6) (-15) (-10) (-11) (-7)
  let checked := (projections s).flatMap (project c)
  checked ++ inc c used ++ refund atGas charge ++ put 0 ++
  (projections s).map (fun p => frame p.input) ++ [frame (c+2),ret] ++
  faults s ++ emptyGas s c (pick s 12 12 12 18 24 19 12) ++ errors s ++
  imm (-1) (-1) 0x403 1 ++ [ins (-3) (-1) 0 0x4001,push (-1)] ++
  imm 0 (-2) 0x4820 1 ++ [ret]

def words := entry s ++ firstStep s ++ loopStep s ++ finish s

def locations : List (Nat × Nat) :=
  let a := (entry s).length
  let b := a+(firstStep s).length
  let c := b+(loopStep s).length
  let offsets := (projections s).foldl (fun (pair : Nat × List (Nat × Nat)) p =>
    (pair.1+(project (rc s) p).length, pair.2 ++
      [(pair.1,1),(pair.1+(if p.kind=unsigned128 then 2 else 4),1)])) (c,[])
  [(a,1)] ++ (if s=inventory then [(a+21,1),(a+23,1)] else []) ++
    [(b,1)] ++ offsets.2 ++ [((words s).length-7,1)]

def castText (p : Cast) : List String :=
  if p.kind=unsigned128 then
    [s!"%\{ memory[ap + 0] = memory[fp + {p.input}] < {R} %}",
     s!"%\{ (memory[ap + 3], memory[ap + 4]) = divmod(memory[fp + {p.input}], {R}) %}"]
  else
    [s!"%\{ memory[ap + 0] = (memory[fp + {p.input}] + {adjustment p}) % PRIME < {capacity p} %}",
     "%{\n(value, scalar) = (memory[ap + -1], " ++ toString (multiplier p) ++
     ")\nx = min(value // scalar, 340282366920938463463374607431768211454)\ny = value - x * scalar\nmemory[ap + 0] = x\nmemory[ap + 1] = y\n%}"]

def hintText : List String :=
  let gas (n i : Int) := s!"%\{ memory[ap + 0] = {n} <= memory[fp + {i}] %}"
  let extra := if s=inventory then
    [s!"%\{ memory[ap + 0] = (memory[ap + -1] + {(2:Nat)^127}) % PRIME < {R} %}",
     s!"%\{ memory[ap + 0] = memory[ap + -2] < {R} %}"] else []
  [gas (firstCharge s) (initial s+1)] ++ extra ++ [gas (loopCharge s) (rc s+1)] ++
    (projections s).flatMap castText ++ ["%{ memory[ap + 0] = segments.add() %}"]

end Collective.Encode
