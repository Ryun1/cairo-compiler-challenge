namespace ReplayCorrelation
open Normalize

def terms : List String → Option (List Input)
  | [] => some []
  | id :: k :: rest => do
    let i ← id.toNat?
    let v ← k.toInt?
    return (if i = 0 then none else some i,v) :: (← terms rest)
  | _ => none

def readRow (s : String) : Option Bool := do
  let cap :: a :: b :: l1 :: h1 :: l2 :: h2 :: l3 :: h3 :: ts := s.splitOn " " | none
  let lows := [0,← l1.toInt?,← l2.toInt?,← l3.toInt?]
  let highs := [0,← h1.toInt?,← h2.toInt?,← h3.toInt?]
  let lo := fun i : Nat => lows[i]?.getD 0
  let hi := fun i : Nat => highs[i]?.getD 0
  return accept lo hi (← cap.toInt?) (← a.toInt?) (← b.toInt?) (← terms ts)

end ReplayCorrelation

def main (args : List String) : IO Unit := do
  let [file] := args | throw (IO.userError "expected a witness file")
  let input ← IO.FS.Handle.mk file .read
  let output ← IO.getStdout
  repeat
    let row ← input.getLine
    if row.isEmpty then break
    let some answer := ReplayCorrelation.readRow row.trimAscii.toString | throw (IO.userError "invalid row")
    output.putStrLn (if answer then "1" else "0")
