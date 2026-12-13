namespace Fusion
def frame (n : Nat) := "[fp + -" ++ toString n ++ "]"
def push (s : String) := "[ap + 0] = " ++ s ++ ", ap++;"
def payload (plus : Bool) (w : Nat) : Nat :=
  ("u" ++ toString w ++ (if plus then "_add" else "_sub") ++ " Overflow").toList.foldl
    (fun acc c => acc*256 + c.toNat) 0

-- The caller supplies n+1 operands and one range-check pointer.
-- Earlier writes become ap-1 at the next arithmetic instruction.
def render (plus : Bool) (w n : Nat) : List String :=
  let b := 2^w
  let r := frame (n+4)
  let rc := "[" ++ r ++ " + 0];"
  let step := push (r ++ " + 1")
  let cells := (List.range n).map fun i =>
    let a := if i=0 then frame (n+3) else "[ap + -1]"
    let x := frame (n+2-i)
    if plus then push (a ++ " + " ++ x) else a ++ " = [ap + 0] + " ++ x ++ ", ap++;"
  let branch := "jmp rel 7 if [ap + 0] != 0, ap++;"
  let test := if plus then
    ["%{ memory[ap + 0] = " ++ toString R ++ " <= (memory[ap + -1] + -" ++ toString b ++ ") % PRIME %}",
     branch,"[ap + -2] = [ap + 0] + " ++ toString b ++ ", ap++;",
     "[ap + -1] = " ++ rc,"jmp rel 15;",push ("[ap + -2] + " ++ toString (R-b)),
     "[ap + -1] = " ++ rc,"ap += 8;"]
    else
    ["%{ memory[ap + 0] = (memory[ap + -1] + 0) % PRIME < " ++ toString R ++ " %}",
     branch,push ("[ap + -2] + " ++ toString R),"[ap + -1] = " ++ rc,
     "jmp rel 13;","[ap + -2] = " ++ rc,"ap += 9;"]
  cells ++ test ++
    [step,push "0",push "0",push "[ap + -14]","ret;",
     "call rel 9;",step,push "1",push "[ap + -4]",push "[ap + -4]","ret;",
     push (toString (payload plus w)),"call rel 3;","ret;",
     "%{ memory[ap + 0] = segments.add() %}","ap += 1;",
     "[fp + -3] = [[ap + -1] + 0];",push "[ap + -1]",push "[ap + -2] + 1","ret;"]
end Fusion
