-- Complete signed instruction words, gas constants, call offsets and
-- hint payloads. Reuse the original independent instruction encoder.
namespace Filter.Encode
open Index.Encode

inductive Shape where
  | select_indices | select_prices | select_rows | match_positions | running_check
  deriving DecidableEq
open Shape
variable (s : Shape)

def pick {α : Type} (indices rows matchesKey arithmetic : α) : α :=
  match s with
  | select_indices | select_prices => indices
  | select_rows => rows
  | match_positions => matchesKey
  | running_check => arithmetic

def scalar : Bool := s == running_check
def rc : Int := if scalar s then -9 else -10
def fee : Int := pick s 2640 2540 2370 2540
def bump (x k : Int) := imm 0 x 0x4820 k
def twice (x : Int) := [push x,push x]
def skipSlot := imm (-1) (-1) 0x403 1
def read (x d : Int) := ins 0 x d 0x4802

def entry : Words :=
  let a := [frame (-7), frame (-6)] ++ put 0 ++ [frame (-5),frame (-4)]
  if scalar s then
    a ++ [frame (-3)] ++ put 0 ++ call 19 ++ jnz (-3) 10 ++ twice (-5) ++
      put 0 ++ put 0 ++ [push (-6),ret] ++ twice (-5) ++ panicRet
  else
    let args := if s=match_positions then [push (-6),push (-7),frame (-3)]
                else [frame (-3),push (-7),push (-8)]
    skipSlot ++ a ++ args ++ call 18 ++ jnz (-4) 9 ++ twice (-6) ++ put 0 ++
      twice (-6) ++ [ret] ++ twice (-6) ++ panicRet

def body : Words :=
  let c := rc s
  let test := if s=match_positions then
      [ins (-1) 0 (-3) 0x4828] ++ jnz (-1) 4 ++ jump 35
    else
      [ins (-1) 1 (c+5) 0x4828] ++ imm (-1) (-1) 0xa02 7 ++
      bump (-1) R ++ [check c 1] ++ jump (pick s 36 37 0 33) ++ [check c 1]
  withdraw c (fee s) (pick s 96 95 92 89) ++
    nonempty (c+3) (pick s 78 77 74 72) ++ [read (c+3) 0] ++ test

-- For a record the first path accepts the quote; for the other
-- filters the second path accepts. Keep the original order relative
-- to the checked tick, including a write just before a failed tick.
def effect (second : Bool) : Words :=
  if second then
    match s with
    | select_indices => [ins (-8) (-3) 0 0x4003]
    | select_prices => [ins (-4) (-3) 0 0x4002]
    | match_positions => [ins (-8) (-4) 0 0x4003]
    | select_rows => []
    | running_check => imm 0 (-3) 0x4842 7
  else if s=select_rows then [read (-7) 1,check (-3) 0]
  else []

def panicValue : Words :=
  if scalar s then panicRet else put 1 ++ put 0 ++ twice (-6) ++ [ret]

def args (second : Bool) : Words :=
  let pack (endPtr : Int) (keep : Bool) :=
    [frame (endPtr-1)] ++ (if keep then inc endPtr 1 else [frame endPtr])
  match s with
  | select_rows => [frame (-5)] ++ pack (-3) (!second)
  | match_positions => pack (-4) second ++ [frame (-3)]
  | running_check => [frame (-4), if second then ins 0 (-9) (-7) 0x4828 else frame (-3)]
  | _ => [frame (-5)] ++ pack (-3) second

def path (second : Bool) : Words :=
  let c := rc s
  let r := if s=match_positions then 1 else 2
  let stride := if s=select_rows then 2 else 1
  let refund := if second || s=select_rows then 0 else if s=match_positions then 200 else 300
  let gas := if second then pick s (-7) (-7) (-5) (-8) else pick s (-6) (-7) (-5) (-6)
  let restore (x : Int) := if refund=0 then [push x] else bump x refund
  let success := if second then pick s 14 14 14 12 else pick s 15 14 15 13
  let failure := if second then pick s 50 49 50 43 else pick s 84 81 84 75
  let back := if second then pick s (-88) (-87) (-84) (-82) else pick s (-55) (-56) (-51) (-52)
  effect s second ++ imm (c+2) 0 0x4821 (2^32-1) ++ jnz (-1) success ++
    call failure ++ inc c r ++ restore (gas-9) ++ panicValue s ++
    restore gas ++ inc c r ++ [push (-2)] ++ inc (c+2) 1 ++ inc (c+3) stride ++
    [frame (c+4)] ++ args s second ++ call back ++ [ret]

def exitWords : Words :=
  let c := rc s
  let normal := if scalar s then [frame (-3)]
    else if s=match_positions then [frame (-5),frame (-4)] else [frame (-4),frame (-3)]
  inc c 1 ++ bump (-3) (fee s+700) ++ put 0 ++ normal ++ [frame (c+2),ret] ++
    call (if scalar s then 15 else 17) ++ inc c 1 ++ [frame (c+1)] ++ panicValue s

def panicLabels : Words :=
  put 155785504323917466144735657540098748279 ++ call 8 ++ [ret] ++
    put 375233589013918064796019 ++ call 3 ++ [ret] ++
    skipSlot ++ [ins (-3) (-1) 0 0x4001,push (-1)] ++ bump (-2) 1 ++ [ret]

def words := entry s ++ body s ++ path s false ++ path s true ++ exitWords s ++ panicLabels

def locations : List (Nat × Nat) :=
  let pc := (entry s).length
  (if scalar s then [] else [(0,1)]) ++ [(pc,1)] ++
    (if s=match_positions then [] else [(pc+17,1)]) ++ [((words s).length-7,1)]

def hintText : List String :=
  let seg := "%{ memory[ap + 0] = segments.add() %}"
  let gas := "%{ memory[ap + 0] = " ++ toString (fee s) ++
             " <= memory[fp + " ++ toString (rc s+1) ++ "] %}"
  let bits : Nat := if s=select_rows then 16 else if s=select_prices then 64 else 32
  let lt := "%{ memory[ap + -1] = memory[ap + 0] < " ++ toString (2^bits : Nat) ++ " %}"
  (if scalar s then [] else [seg]) ++ [gas] ++
    (if s=match_positions then [] else [lt]) ++ [seg]
end Filter.Encode
