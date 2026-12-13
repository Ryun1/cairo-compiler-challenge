-- Test adapter for the pure acceptance function. Input starts with
-- a proposed magnitude limit, then triples of direction and bounds.
def parseBound : List String → Option (List Schedule.Bound)
  | [] => some []
  | d :: a :: b :: rest => do
    let flag ← match d with
      | "0" => some false
      | "1" => some true
      | _ => none
    let l ← a.toInt?
    let h ← b.toInt?
    return ⟨flag,l,h⟩ :: (← parseBound rest)
  | _ => none

def readCase (line : String) : Option Bool := do
  let hdr :: rest := line.splitOn " " | none
  let cap ← hdr.toInt?
  return Schedule.accept cap (← parseBound rest)

def main (args : List String) : IO Unit := do
  let [file] := args | throw (IO.userError "expected a witness file")
  let input ← IO.FS.Handle.mk file .read
  let output ← IO.getStdout
  repeat
    let row ← input.getLine
    if row.isEmpty then break
    let some answer := readCase row.trimAscii.toString | throw (IO.userError "invalid row")
    output.putStrLn (if answer then "1" else "0")
