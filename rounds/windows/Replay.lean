/- Closed symbolic replay of the retained Option-returning frame readers.
   A value (a, b) denotes a * len + b, with len the number of cells,
   before field reduction. Addresses use their own segment and offsets.
   Every hint choice is supplied independently of its intended meaning. -/
namespace Replay

inductive Cell where
  | val (a b : Int)
  | ptr (a b : Int)
  | rc (index : Int)
  | elem (index : Int)
  | choice
  deriving DecidableEq, Repr

open Cell

def add : Cell → Cell → Option Cell
  | val a b, val c d => some (val (a+c) (b+d))
  | ptr a b, val c d | val c d, ptr a b => some (ptr (a+c) (b+d))
  | rc n, val 0 b => some (rc (n+b))
  | _, _ => none

def sub : Cell → Cell → Option Cell
  | val a b, val c d | ptr a b, ptr c d => some (val (a-c) (b-d))
  | _, _ => none

structure State where
  pc : Nat := 0
  ap : Int := 0
  stack : List (Int × Cell) := [(-5,rc 0),(-4,ptr 0 0),(-3,ptr 1 0)]
  guardLen : Option Bool := none
  checks : List Cell := []
  branches : List Bool := []
  width : Int
  capacity : Int

def read (s : State) (i : Int) := s.stack.lookup i

def fresh (s : State) (i : Int) (x : Cell) : Option State := do
  guard (i ≥ 0 && (read s i).isNone)
  return { s with stack := (i,x) :: s.stack }

/- Solve dst = left + right with one unknown. -/
def affine (s : State) (dst left right : Int) : Option State := do
  match read s dst, read s left, read s right with
  | none, some a, some b => fresh s dst (← add a b)
  | some x, none, some b => fresh s left (← sub x b)
  | some x, some a, none => fresh s right (← sub x a)
  | _, _, _ => none

def indirect (s : State) (dst base off : Int) : Option State := do
  let ptr 0 i ← read s base | none
  guard (0 ≤ i+off && i+off < s.capacity)
  fresh s dst (elem (i+off))

structure Result where
  nonempty : Option Bool
  checks : List Cell
  value : List Cell
  deriving DecidableEq, Repr

def finish (s : State) : Option Result := do
  guard s.branches.isEmpty
  let offset := s.ap-s.width-2
  guard (offset ≥ 0 && read s offset == some (rc s.checks.length))
  let data ← (List.range (s.width.toNat+1)).mapM fun (i : Nat) => read s (offset+1+i)
  return ⟨s.guardLen,s.checks.reverse,data⟩

def off (w : Nat) (shift : Nat) : Int := ((w / 2^shift % 65536 : Nat) : Int) - 32768

def run (code : List Nat) : Nat → State → Option Result
  | 0, _ => none
  | fuel+1, s => do
    let w ← code[s.pc]?
    let a := off w 0
    let b := off w 16
    let c := off w 32
    let f := w / 2^48
    let ap := s.ap
    let step : State → Nat → Nat → State := fun next size extra =>
      { next with ap := ap+extra, pc := s.pc+size }
    if f == 8331 then
      guard (a == -2 && b == -1 && c == -1)
      return ← finish s
    let next : State ← match f with
      | 263 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s (← code[s.pc+1]?) 0
      | 518 | 2566 => do
        guard (b == -1 && c == 1)
        let take :: rest := s.branches | none
        let delta ← code[s.pc+1]?
        let t := { s with branches := rest }
        let jump := if take then delta else 2
        if f == 518 then
          guard (s.guardLen.isNone && read s (ap+a) == some (val 1 0))
          pure <| step { t with guardLen := some take } jump 0
        else
          pure <| step (← fresh t (ap+a) choice) jump 1
      | 1031 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s 2 (← code[s.pc+1]?)
      | 16386 => do
        guard (read s b == some (rc 0) && c == (s.checks.length : Int))
        let x ← read s (ap+a)
        pure <| step { s with checks := x::s.checks } 1 0
      | 18432 | 18434 => do
        pure <| step (← indirect s (ap+a) (if f == 18434 then b else ap+b) c) 1 1
      | 18438 => do
        guard (b == -1 && c == 1)
        let n ← code[s.pc+1]?
        pure <| step (← fresh s (ap+a) (val 0 n)) 2 1
      | 18442 | 18450 => do
        guard (b == -1)
        let x ← read s (if f == 18442 then c else ap+c)
        pure <| step (← fresh s (ap+a) x) 1 1
      | 18468 | 18470 => do
        guard (c == 1)
        let n ← code[s.pc+1]?
        let x ← read s (if f == 18470 then b else ap+b)
        pure <| step (← fresh s (ap+a) (← add x (val 0 n))) 2 1
      | 18500 => do
        guard (c == 1)
        let n ← code[s.pc+1]?
        let val 0 k ← read s (ap+b) | none
        pure <| step (← fresh s (ap+a) (val 0 (k*n))) 2 1
      | 18473 | 18480 | 18481 | 18482 => do
        let dst := if f == 18473 || f == 18481 then a else ap+a
        let left := if f == 18482 then b else ap+b
        let right := if f == 18473 then c else ap+c
        pure <| step (← affine s dst left right) 1 1
      | _ => none
    run code fuel next

def output (cells : Nat) (ok : Bool) : List Cell :=
  if ok then val 0 0 :: (List.range cells).map fun (i : Nat) => elem i
  else val 0 1 :: List.replicate cells (val 0 0)

/- At the k-th failure the source has consumed the first k elements.
   For the target k=0 means any insufficient input. -/
def outcome (grouped : Bool) (n size k : Nat) : Result :=
  let width : Int := n*size
  let success := k==n
  let first := if grouped then none else some (k != 0)
  let checks := if grouped then
      [if success then val 1 (-width) else val (-1) (width-1)]
    else
      let hits := (List.range (k-1)).map fun (i : Nat) => val 1 (-((i+1)*(size : Int))-1)
      if success || k==0 then hits else hits ++ [val (-1) (k*size)]
  ⟨first,checks,output (n*size) success⟩

def exact (code : List Nat) (grouped : Bool) (n size k : Nat) : Bool :=
  let selected := if grouped then [k==n]
    else List.replicate k true ++ if k==n then [] else [false]
  run code 140 { width := n*size, capacity := n*size, branches := selected } == some (outcome grouped n size k)

end Replay
