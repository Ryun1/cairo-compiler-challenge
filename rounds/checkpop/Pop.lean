/- Replay the two feasible cases for each retained reader. Every
   conditional must test exactly the span end minus the same start.
   The second failure on a nonempty path is then unreachable. -/
namespace Pop
inductive Cell where
  | value (x : Int)
  | pointer (a b : Int)
  | size (w : Int)
  | item (a b : Int)
  deriving DecidableEq, Repr

open Cell

structure State where
  width : Int
  has : Bool
  pc : Nat := 0
  ap : Int := 0
  tests : Nat := 0
  stack : List (Int × Cell) := []

def read (s : State) (i : Int) : Option Cell :=
  if i == -4 then some (pointer 0 0)
  else if i == -3 then some (pointer s.width 0)
  else s.stack.lookup i

def put (s : State) (i : Int) (x : Cell) : Option State := do
  guard (i ≥ 0 && (read s i).isNone)
  return {s with stack := (i,x)::s.stack}

def element (s : State) (dst base offset : Int) : Option State := do
  let pointer a b ← read s base | none
  guard (s.has && 0 ≤ offset && offset < s.width)
  guard ((a == 0 && b == 0) || (a == s.width && b == -s.width))
  put s dst (item a (b+offset))

def finish (s : State) (count : Nat) : Option (Nat × List Cell) := do
  guard (s.ap ≥ count)
  let out ← (List.range count).mapM fun (i : Nat) => read s (s.ap-count+i)
  return (s.tests,out)

def off (word shift : Nat) := ((word / 2^shift % 65536 : Nat) : Int) - 32768

def run (code : List Nat) (count : Nat) : Nat → State → Option (Nat × List Cell)
  | 0, _ => none
  | fuel+1,s => do
    let w ← code[s.pc]?
    let a := off w 0
    let b := off w 16
    let c := off w 32
    let ap := s.ap
    let flags := w / 2^48
    let step : State → Nat → Nat → State := fun t pc inc =>
      {t with ap := ap+inc, pc := s.pc+pc}
    if flags == 8331 then
      guard (a == -2 && b == -1 && c == -1)
      return ← finish s count
    let t ← match flags with
      | 263 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s (← code[s.pc+1]?) 0
      | 518 => do
        guard (b == -1 && c == 1 && read s (ap+a) == some (size s.width))
        let delta ← code[s.pc+1]?
        pure <| step {s with tests := s.tests+1} (if s.has then delta else 2) 0
      | 1031 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s 2 (← code[s.pc+1]?)
      | 18473 => do
        guard (read s a == some (pointer s.width 0) && read s c == some (pointer 0 0))
        pure <| step (← put s (ap+b) (size s.width)) 1 1
      | 18438 => do
        guard (b == -1 && c == 1)
        pure <| step (← put s (ap+a) (value (← code[s.pc+1]?))) 2 1
      | 18442 | 18450 => do
        guard (b == -1)
        let x ← read s (if flags == 18442 then c else ap+c)
        pure <| step (← put s (ap+a) x) 1 1
      | 18432 | 18434 => do
        pure <| step (← element s (ap+a) (if flags == 18434 then b else ap+b) c) 1 1
      | 18469 => do
        let n : Int ← pure (← code[s.pc+1]?)
        guard (c == 1 && n == s.width && read s a == some (pointer s.width 0))
        pure <| step (← put s (ap+b) (pointer s.width (-n))) 2 1
      | 18468 | 18470 => do
        guard (c == 1)
        let n : Int ← pure (← code[s.pc+1]?)
        let pointer x y ← read s (if flags == 18470 then b else ap+b) | none
        pure <| step (← put s (ap+a) (pointer x (y+n))) 2 1
      | _ => none
    run code count fuel t

end Pop
