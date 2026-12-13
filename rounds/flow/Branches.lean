-- Combined with Flow.lean by branches.py.
namespace Branches
open Flow

-- Model two straight-line arms ending in ret, preceded by a conditional jump.
-- Every push advances AP by one. fp[-3] contains the boolean selector.
inductive Push
  | zero
  | frame (slot : Nat)
  | back (cells : Nat)
  | product (left right : Nat)

def frameText (n : Nat) := "[fp + -" ++ toString n ++ "]"
def render (inst : Push) : String :=
  let rhs := match inst with
    | .zero => "0"
    | .frame n => frameText n
    | .back n => "[ap + -" ++ toString (n+1) ++ "]"
    | .product a b => frameText a ++ " * " ++ frameText b
  "[ap + 0] = " ++ rhs ++ ", ap++;"

structure Code where
  no : List Push
  yes : List Push

-- An immediate zero occupies an extra word. Count both jump words and the
-- first arm's ret. The offset is relative to the jump's PC.
def size : Push → Nat
  | .zero => 2
  | _ => 1

def assembly (c : Code) : List String :=
  let offset := 3 + (c.no.map size).sum
  let jump := "jmp rel " ++ toString offset ++ " if [fp + -3] != 0;"
  [jump] ++ c.no.map render ++ ["ret;"] ++ c.yes.map render ++ ["ret;"]

def execute (fp : Nat → Nat) : List Push → List Nat → Option (List Nat)
  | [], stack => some stack
  | inst :: rest, stack => do
    let v ← match inst with
      | .zero => some 0
      | .frame n => some (fp n)
      | .back n => stack[n]?
      | .product a b => some ((fp a * fp b) % p)
    execute fp rest (v :: stack)

def run (c : Code) (selector : Bool) (fp : Nat → Nat) :=
  execute fp (if selector then c.yes else c.no) []

end Branches
