-- Reuse the word-level instruction primitives and cursor input layout.
namespace Signed.Totals.Encode
open Index.Encode Index.Encode.Shape
open Advance.Encode (advanceInputs loopingGas)

structure Plan where
  narrow : Bool
  paired : Bool
  subtract : Bool

variable (p : Plan)

def layout : Shape := if p.paired then dot else if p.narrow then short else long
def startGas : Int := if p.paired then (if p.narrow then 2070 else 1970)
                      else if p.subtract then 1570 else 1370
def singleFrame := p.paired && p.subtract
def lowPair := p.paired && p.narrow

-- The full-width debit uses a direct zero-initialized call.
-- Other shapes peel the first item in a specialized entry.
def entry : Words :=
  if singleFrame p then
    [frame (-8),frame (-7)] ++ put 0 ++ inputs dot 2 ++ put 0 ++
    call 19 ++ jnz (-3) 10 ++ [push (-5),push (-5)] ++ put 0 ++ put 0 ++
    [push (-6),ret,push (-5),push (-5)] ++ panicRet
  else publicEntry (layout p)

def firstItem : Words :=
  let s := layout p
  let rc := base s
  let read := ins 0 (rc+2) 0 0x4802
  let extra : Int := if lowPair p then 1 else if p.subtract then 3 else 0
  let pre : Words :=
    if p.paired then
      [read] ++ nonempty (-4) (18+extra) ++ [ins 0 (-4) 0 0x4802] ++
      (if p.narrow then [ins 0 (-3) (-1) 0x4850] else [])
    else if p.subtract then [read] ++ put 0 else []
  let term := if p.paired then (if p.narrow then push (-8) else ins 0 (-10) (-8) 0x4850)
              else if p.subtract then ins (-6) 0 (-7) 0x4830 else read
  let gas := if p.paired then -6-extra else if p.subtract then -5 else -3
  if singleFrame p then [] else
    withdraw rc (startGas p) ((if p.paired then 53 else 33)+extra) ++
    nonempty (rc+2) ((if p.paired then 34 else 14)+extra) ++ pre ++
    inc rc 1 ++ [push gas] ++ put 1 ++ advanceInputs s 2 ++
    [term] ++ call (if p.paired then 34 else 24) ++ [ret] ++
    (if p.paired then fail rc 1 (-13) (if p.narrow then 146 else 143) else []) ++
    inc rc 1 ++ imm 0 (-3) 0x4820 (startGas p+700) ++ put 0 ++ put 0 ++ put 0 ++
    [ret] ++ call ((if p.paired then 127 else 102)+(if p.narrow then 3 else 0)) ++
    inc rc 1 ++ [frame (rc+1)] ++ panicRet

-- The tick check remains in source order. In the narrow paired form
-- the product materializes before that check. No signed range check
-- for the sum is emitted before the next recursive call.
def stepWords : Words :=
  let s := layout p
  let rc := base s-2
  let pre : Words := if p.paired then
      [ins 0 (-7) 0 0x4802] ++ nonempty (-5) 33 ++ [ins 0 (-5) 0 0x4802] ++
      (if p.narrow then [ins 0 (-3) (-1) 0x4850] else [])
    else []
  let term := if p.paired then (if p.narrow then [] else [ins 0 (-4) (-2) 0x4850])
              else [ins 0 (-5) 0 0x4802]
  let update := if p.subtract then ins (-3) 0 (base s) 0x4831
                else ins 0 (-3) (base s-(if lowPair p then 1 else 0)) 0x4832
  let tick := if singleFrame p then 86 else if p.paired then (if p.narrow then 98 else 96)
              else if p.narrow then 81 else 78
  let gas := if p.paired then -8 else -5
  withdraw rc (loopingGas s) ((if p.paired then 97 else 77)+(if p.narrow then 3 else 0)) ++
  nonempty (rc+3) (if p.paired then 49 else 29) ++ pre ++
  imm (rc+2) 0 0x4821 (2^32-1) ++ jnz (-1) 12 ++
  fail rc 1 (gas-7-(if lowPair p then 1 else 0)) tick ++
  term ++ inc rc 1 ++ [push gas] ++ inc (rc+2) 1 ++ advanceInputs s 1 ++
  [update] ++ call (if p.paired then -49 else -39) ++ [ret] ++
  (if p.paired then fail rc 1 (-13)
      (if singleFrame p then 65 else if p.narrow then 63 else 60)
   else [])

def radius : Int := if p.narrow then 2^63 else 2^127
def scalar : Int := if p.narrow then H else H-1
def remainder : Int := if p.narrow then 2*H+1-2^64 else 2*(H-1)+1

def cast (rc : Int) : Words :=
  branch 18 ++ imm (-3) 0 0x4821 (radius p) ++ imm 2 0 0x4840 (scalar p) ++
  [ins (-2) 1 0 0x4830,ins (-1) rc 1 0x4802] ++
  imm 0 (-2) 0x4820 (R-remainder p) ++ [ins (-1) rc 2 0x4802,ins (-5) rc 3 0x4002] ++
  imm (-5) (-1) 0x4020 (R-1) ++ jnz (-1) (if p.narrow then 19 else 16) ++
  imm (-1) (-1) 0x4023 1 ++ inc (-3) (radius p) ++ [check rc 1] ++
  (if p.narrow then inc (-3) (R-radius p) ++ [check rc 2] else [])

def finish : Words :=
  let s := layout p
  let rc := base s-2
  let error := (if p.narrow then "i64" else "i128") ++
               (if p.subtract then "_sub Underflow" else "_add Underflow")
  let errors :=
    if singleFrame p then panic "u32_add Overflow" 18 ++ panic "Index out of bounds" 13 ++
      panic error 8 ++ panic "Out of gas" 3
    else (if p.paired then panic "Index out of bounds" 18 else []) ++
      panic "Out of gas" 13 ++ panic "u32_add Overflow" 8 ++ panic error 3
  cast p rc ++ inc rc (if p.narrow then 3 else 2) ++
  imm 0 (if p.narrow then -6 else -5) 0x4820 (loopingGas s + (if p.narrow then 60 else 330)) ++
  put 0 ++ [frame (-3),frame (rc+2),ret] ++
  fail rc 4 (-18) (if p.paired && !singleFrame p then 35 else 30) ++
  call (if singleFrame p then 25 else if p.paired then 15 else 10) ++ inc rc 1 ++
  [frame (rc+1)] ++ panicRet ++ errors ++
  imm (-1) (-1) 0x403 1 ++ [ins (-3) (-1) 0 0x4001,push (-1)] ++
  imm 0 (-2) 0x4820 1 ++ [ret]

def words := entry p ++ firstItem p ++ stepWords p ++ finish p

def positions : List (Nat × Nat) :=
  let a := (entry p).length
  let b := a + (firstItem p).length
  let c := b + (stepWords p).length
  (if singleFrame p then [] else [(a,1)]) ++ [(b,1),(c,1),(c+4,1),((words p).length-7,1)]

def hintText : List String :=
  let s := layout p
  let gas (n i : Int) := s!"%\{ memory[ap + 0] = {n} <= memory[fp + {i}] %}"
  (if singleFrame p then [] else [gas (startGas p) (base s+1)]) ++
  [gas (loopingGas s) (base s-1),
   s!"%\{ memory[ap + 0] = (memory[fp + -3] + {radius p}) % PRIME < {2*radius p} %}",
   "%{\n(value, scalar) = (memory[ap + -1], " ++ toString (scalar p) ++
   ")\nx = min(value // scalar, 340282366920938463463374607431768211454)\ny = value - x * scalar\nmemory[ap + 0] = x\nmemory[ap + 1] = y\n%}",
   "%{ memory[ap + 0] = segments.add() %}"]
end Signed.Totals.Encode
