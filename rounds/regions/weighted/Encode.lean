-- Independent encoding of the dynamic floor helper call site. The original
-- generic helper is still present as a separate standalone root.
namespace Weighted.Encode
open Word.Encode Region
local notation "K" => (2^64 : Nat)

def write : Int := assertEq + advance
def sum : Int := write + addFlag
def mult : Int := write + 2^6

def frame (weight : Option Nat) : Int := if weight.isSome then -5 else -6

def scale (weight : Option Nat) (x base : Int) : Words :=
  match weight with
  | .none => [instruction 0 x (-4) (mult+base+8)]
  | .some y => imm 0 x (mult+base) y

-- RC first bounds r, then d-(r+1), then q. Last two instructions
-- enforce q*d and lhs = q*d+r respectively. FP[-3] is d.
def short (ptr offset lhs base : Int) : Words :=
  [instruction 4 ptr offset (write+2)] ++ imm (-1) 3 sum 1 ++
  [instruction (-3) (-1) (-2) (sum+16+1),
   instruction (-2) ptr (offset+1) (write+2),
   instruction (-1) ptr (offset+2) (write+2),
   instruction (-3) (-3) (-2) (assertEq+2^6+2+16),
   instruction lhs (-3) (-1) (assertEq+addFlag+16+base)]

-- RC now starts seven slots past the original pointer, after the
-- denominator test and the two short divisions.
def splitCode (ptr : Int) : Words :=
  imm 0 (-1) (advance+2+2^9) 22 ++
  [instruction 3 ptr 7 (write+2),instruction 3 ptr 8 (write+2)] ++
  imm (-2) 1 mult R ++ [instruction (-5) (-3) 1 (sum+16)] ++
  imm (-3) (-1) sum (-(Wide.H : Int)) ++
  jnz (-4) 6 ++ imm (-3) (-1) (assertEq+addFlag) (R-1 : Nat) ++ jump 4 ++
  imm (-3) (-2) (assertEq+addFlag) (R-Wide.H : Nat) ++
  [instruction (-3) ptr 9 (assertEq+2)] ++ jnz (-2) 15 ++
  imm (-1) (-1) (assertEq+addFlag+3) 1 ++
  [instruction (-2) ptr 7 (assertEq+2)] ++ bump 5

def someValue (ptr checks result : Int) : Words :=
  imm 0 ptr (sum+2) checks ++ pushConst 0 ++ pushConst 0 ++ [push result, ret]

def lower (weight : Option Nat) : Words :=
  let ptr := frame weight
  short ptr 1 (ptr+1) 1 ++ scale weight (-1) 0 ++
  short ptr 4 (-6) 0 ++ scale weight (-8) 0 ++
  [instruction 0 (-1) (-3) (sum+16)] ++ splitCode ptr ++
  someValue ptr 8 (-10) ++
  imm 0 ptr (sum+2) 10 ++ pushConst 0 ++ pushConst 1 ++ pushConst 0 ++ [ret]

-- On the root template the hint selects which of q or d must
-- pass the fourth check. The model considers either possibility.
def constraint (cap : Nat) (root : Bool) : Words :=
  let shift : Int := (R - cap : Nat)
  let q := imm (-3) (-1) sum shift
  if root then imm (-3) (-1) (advance+2+2^9) 6 ++
      imm (-3) (-3) (sum+2) shift ++ jump 4 ++ q
  else q

def upper (weight : Option Nat) (cap : Nat) (root : Bool) : Words :=
  let ptr := frame weight
  let dest : Int := if root then 5 else 4
  bump (16-dest) ++ scale weight (ptr+1) 2 ++
  [instruction dest ptr 1 (write+2),instruction dest ptr 2 (write+2)] ++
  imm (-2) (dest-1) sum 1 ++
  [instruction (-3) (-2) (-3) (sum+16+1),instruction (-3) ptr 3 (write+2)] ++
  constraint cap root ++
  [instruction (-4) ptr 4 (assertEq+2),
   instruction (-3) (-3) (-2) (assertEq+2^6+2+16),
   instruction (-3-dest) (-3) (-1) (assertEq+addFlag+16)] ++
  someValue ptr 5 (-5)

def partition (ptr lowerLength : Int) : Words :=
  imm 0 (-1) (advance+2+2^9) 7 ++ imm 0 (-3) (sum+2) (-(K : Int)) ++
  [instruction (-1) ptr 0 (assertEq+2)] ++ jump (5+lowerLength) ++
  imm 0 (-3) (sum+2) (R-K : Nat) ++ [instruction (-1) ptr 0 (assertEq+2)]

def failPacket : Nat :=
  "Division by 0".toList.foldl (fun x c => x*256+c.toNat) 0

def failure : Words :=
  pushConst failPacket ++ call 3 ++ [ret] ++ bump 1 ++
  [instruction (-3) (-1) 0 (assertEq+1),push (-1)] ++
  imm 0 (-2) sum 1 ++ [ret]

def body (weight : Option Nat) (cap : Nat) (root : Bool) : Words :=
  let ptr := frame weight
  let lo := lower weight
  let hi := upper weight cap root
  let nonzero := partition ptr lo.length ++ lo ++ hi
  imm (-3) (-1) (3+2^9) 12 ++ bump 13 ++ call (8+nonzero.length) ++
  [instruction 0 (-1) ptr (write+2+8)] ++ pushConst 1 ++
  [push (-4),push (-4),ret] ++ nonzero ++ failure

def sites (weight : Option Nat) (root : Bool) : List (Nat × Nat) :=
  let e := if weight.isSome then 1 else 0
  let h := 237+3*e
  [(163,1),(173,1),(182+e,1),(192+2*e,1),(194+2*e,1),(h,1)] ++
  (if root then [(h+6,1)] else []) ++ [(h+(if root then 30 else 24),1)]

def divmodHint (off : Nat) (value : String) : String :=
  "%{ (memory[ap + " ++ toString off ++ "], memory[ap + " ++ toString (off+1) ++
  "]) = divmod(" ++ value ++ ", memory[fp + -3]) %}"

def recipe (weight : Option Nat) (cap : Nat) (root : Bool) : List String :=
  ["%{ memory[ap + 0] = " ++ toString R ++ " <= (memory[fp + -3] + -" ++
    toString K ++ ") % PRIME %}",
   divmodHint 3 ("memory[fp + " ++ toString (frame weight + 1) ++ "]"),
   divmodHint 3 "memory[ap + -1]"] ++ hints.take 2 ++
  [divmodHint (if root then 5 else 4) "memory[ap + -1]"] ++
  (if root then ["%{ memory[ap + -3] = memory[ap + 0] < " ++ toString cap ++ " %}"] else []) ++
  hints.drop 4

end Weighted.Encode
