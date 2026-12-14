/- Extend the checked prefix interpreter to count and divide by
   element width and observe the original checked subtraction.
   Values are affine in element count N. Full direct reads, pointer
   segment identity and every returned word are checked on success
   and short-input paths. Panic helpers lie beyond infeasible checks. -/
namespace Cursor
open Replay Replay.Cell Projection Sparse

def execute (code : List Nat) (size n : Int) : Nat → State → Option Result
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
    -- A panic call is reached only on an infeasible subtraction or slice
    -- branch. Capture the checks accumulated before the call.
    if f == 4356 then
      guard (a == 0 && b == 1 && c == 1 && s.branches.isEmpty)
      return ⟨s.guardLen,s.checks.reverse,[]⟩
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
          guard (s.guardLen.isNone && read s (ap+a) == some (val size 0))
          pure <| step { t with guardLen := some take } jump 0
        else
          if a == -1 then
            -- Keep the exact operand for the <2^32 subtraction hint.
            guard (read s ap == some (val 1 (-n)))
          else guard (a == 0)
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
        -- Clip.exactLength proves uniqueness of the division witness.
        let t ← match read s (ap+a),read s (ap+b) with
          | none, some (val x y) => fresh s (ap+a) (val (x*n) (y*n))
          | some (val x 0), none => do
            guard (n == x && x == size && size ≥ 1 && size ≤ 64)
            fresh s (ap+b) (val 1 0)
          | _,_ => none
        pure <| step t 2 1
      | 18473 | 18480 | 18481 | 18482 => do
        let dst := if f == 18473 || f == 18481 then a else ap+a
        let left := if f == 18482 then b else ap+b
        let right := if f == 18473 then c else ap+c
        pure <| step (← affine s dst left right) 1 1
      | _ => none
    execute code size n fuel next

def branchList (k : Nat) (grouped : Bool) (stop : End) : List Bool :=
  let reads := if grouped then [stop != .miss]
    else List.replicate k true ++ (if stop == .miss then [false] else [])
  reads ++ match stop with
  | .miss => []
  | .subFail => [false]
  | .sliceFail => [true,false]
  | .hit => if grouped then [true] else [true,true]

def outputs (fields : List Nat) (size : Nat) (stop : End) : List Cell :=
  match stop with
  | .hit =>
    [val 0 0,val 0 0] ++ selected fields size ++ [ptr 0 (needed fields * size),ptr size 0]
  | .miss =>
    [val 0 0,val 0 1] ++ List.replicate (fields.length * size + 2) (val 0 0)
  | _ => []

def verifyPath (code : List Nat) (fields : List Nat) (size k : Nat)
    (grouped : Bool) (stop : End) : Bool :=
  let n := needed fields
  let reads := if grouped then targetResult fields size (stop != .miss)
    else sourceResult fields size k
  let expected := append size reads (extra n grouped stop) (outputs fields size stop)
  let init : State := {
    width := fields.length*size+3, capacity := n*size, branches := branchList k grouped stop,
    stack := [(-5,rc 0),(-4,ptr 0 0),(-3,ptr size 0)] }
  execute code size n 200 init == some expected

end Cursor
