-- Check the entire printed CASM instruction list. Operand addresses
-- recovered from the arithmetic prefix must also form a well-defined
-- program in Region.run over the original source parameters.
namespace Wide
open Region
open Fusion (frame push payload)

def tailCode (rc : String) (increment offset : Nat) (plus : Bool) :=
  [push (rc ++ " + 1"),push "0",push "0",push ("[ap + -" ++ toString offset ++ "]"),"ret;",
   "call rel 9;",push (rc ++ " + " ++ toString increment),push "1",push "[ap + -4]",push "[ap + -4]","ret;",
   push (toString (payload plus 128)),"call rel 3;","ret;",
   "%{ memory[ap + 0] = segments.add() %}","ap += 1;",
   "[fp + -3] = [[ap + -1] + 0];",push "[ap + -1]",push "[ap + -2] + 1","ret;"]

def fieldCode (arity : Nat) (code : Code) : List String :=
  let rc := frame (arity+3)
  let read := fun i : Nat => "[" ++ rc ++ " + " ++ toString i ++ "];"
  let r := toString R
  rows arity arity code ++
  ["%{ memory[ap + 0] = memory[ap + -1] < " ++ r ++ " %}",
   "jmp rel 22 if [ap + 0] != 0, ap++;",
   "%{ (memory[ap + 3], memory[ap + 4]) = divmod(memory[ap + -2], " ++ r ++ ") %}",
   "[ap + 3] = " ++ "[" ++ rc ++ " + 0], ap++;",
   "[ap + 3] = " ++ "[" ++ rc ++ " + 1], ap++;",
   "[ap + -2] = [ap + 1] * " ++ r ++ ", ap++;",
   "[ap + -5] = [ap + -3] + [ap + 1], ap++;",
   "[ap + -3] = [ap + -1] + -" ++ toString H ++ ", ap++;",
   "jmp rel 6 if [ap + -4] != 0;",
   "[ap + -3] = [ap + -1] + " ++ toString (R-1) ++ ";",
   "jmp rel 4;",
   "[ap + -3] = [ap + -2] + " ++ toString (R-H) ++ ";",
   "[ap + -3] = " ++ read 2,
   "jmp rel 15 if [ap + -2] != 0;",
   "[fp + -1] = [fp + -1] + 1;",
   "[ap + -2] = " ++ read 0,
   "ap += 13;"] ++ tailCode rc 3 18 true

def typedCode (plus : Bool) (arity : Nat) (code : Code) : List String :=
  let rc := frame (arity+3)
  let read := "[ap + -1] = [" ++ rc ++ " + 0];"
  let pivot := frame (arity+2)
  let r := toString R
  let check := if plus then "[ap + 1] = " ++ pivot else pivot ++ " = [ap + 1]"
  let fail := if plus then "[ap + -1] = [ap + 0]" else "[ap + 0] = [ap + -1]"
  rows arity arity code ++
  [check ++ " + [ap + -1], ap++;",
   "%{ memory[ap + -1] = memory[ap + 0] < " ++ r ++ " %}",
   "jmp rel 7 if [ap + -1] != 0, ap++;",
   fail ++ " + " ++ r ++ ", ap++;",read,"jmp rel 13;",read,"ap += 9;"] ++
    tailCode rc 1 13 plus

def fieldEq (xs : List Nat) (source emitted : Code) : Prop :=
  let old := run xs source
  let new := run xs emitted
  result old = result new ∧ (bounded R old ↔ result new < R) ∧ bounded P new

def typedEq (xs : List Nat) (source emitted : Code) : Prop :=
  let old := run xs source
  let new := run xs emitted
  let z := xs.headD 0 + result new
  result old = z ∧ (bounded R old ↔ z < R) ∧ bounded R new

end Wide
