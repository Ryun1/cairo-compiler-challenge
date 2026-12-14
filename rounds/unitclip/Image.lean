/- Decode the retained clipping routines over a symbolic length N.
   Numeric and pointer offsets are affine in N. Frame links, PC links,
   arrays, first element, panic payloads and range checks use separate
   sorts. A missing or multiply written stack cell rejects the image. -/
namespace Image

inductive Cell where
  | scalar (a b : Int)
  | ptr (a b : Int)
  | rc (i : Int)
  | frame (n : Int)
  | resume (n : Nat)
  | panicPtr (n : Int)
  | element
  | choice
  deriving DecidableEq, Repr

open Cell

def add : Cell → Cell → Option Cell
  | scalar a b, scalar c d => some (scalar (a+c) (b+d))
  | ptr a b, scalar c d => some (ptr (a+c) (b+d))
  | rc i, scalar 0 c => some (rc (i+c))
  | panicPtr i, scalar 0 c => some (panicPtr (i+c))
  | _, _ => none

def sub : Cell → Cell → Option Cell
  | scalar a b, scalar c d | ptr a b, ptr c d => some (scalar (a-c) (b-d))
  | ptr a b, scalar 0 c => some (ptr a (b-c))
  | _, _ => none

structure State where
  pc : Nat
  ap : Int := 0
  fp : Int := 0
  stack : List (Int × Cell)
  nonempty : Bool
  width : Int
  tested : Nat := 0
  hint : Option Bool
  check : Option Cell := none
  panicValue : Option Cell := none

def init (pc : Nat) (width : Int) (nonempty : Bool) (hint : Option Bool) : State :=
  { pc, width, nonempty, hint, stack := [(-4,ptr 0 0),(-3,ptr width 0),(-5,rc 0)] }

def read (s : State) (n : Int) := s.stack.lookup n

def fresh (s : State) (n : Int) (v : Cell) : Option State := do
  guard (n ≥ 0 && (read s n).isNone)
  return { s with stack := (n,v)::s.stack }

def affine (s : State) (dst left : Int) (right : Cell) : Option State := do
  match read s dst,read s left with
  | none,some x => fresh s dst (← add x right)
  | some x,none => fresh s left (← sub x right)
  | _, _ => none

/- The wide source measures the number of cells and divides by size.
   Clip.exactLength proves uniqueness of that field witness. -/
def scale (s : State) (dst src factor : Int) : Option State := do
  match read s dst, read s src with
  | none, some (.scalar a b) => fresh s dst (scalar (a*factor) (b*factor))
  | some (.scalar a 0), none =>
    guard (a == factor && a == s.width && 0 < a && a ≤ 64)
    fresh s src (scalar 1 0)
  | _, _ => none

structure Result where
  data : List Cell
  tested : Nat
  check : Option Cell
  panicValue : Option Cell
  deriving DecidableEq, Repr

def finish (s : State) (n : Nat) : Option Result := do
  guard (s.hint.isNone && s.tested > 0 && s.ap ≥ n)
  let out ← (List.range n).mapM fun (i : Nat) => read s (s.ap-n+i)
  return ⟨out,s.tested,s.check,s.panicValue⟩

def off (w shift : Nat) : Int := ((w / 2^shift % 65536 : Nat) : Int) - 32768

def run (code : List Nat) (alloc count : Nat) : Nat → State → Option Result
  | 0,_ => none
  | fuel+1,s => do
    let w ← code[s.pc]?
    let a := off w 0
    let b := off w 16
    let c := off w 32
    let f := w / 2^48
    let ap := s.ap
    let fp := s.fp
    let step : State → Nat → Nat → State := fun next size extra =>
      { next with ap := ap+extra, pc := s.pc+size }
    if f == 8331 && fp == 0 then
      guard (a == -2 && b == -1 && c == -1)
      return ← finish s count
    let next : State ← match f with
      | 4356 => do
        guard (a == 0 && b == 1 && c == 1)
        let t ← fresh s ap (frame fp)
        let u ← fresh t (ap+1) (resume (s.pc+2))
        pure <| step { u with fp := ap+2 } (← code[s.pc+1]?) 2
      | 8331 => do
        guard (a == -2 && b == -1 && c == -1)
        let frame saved ← read s (fp-2) | none
        let resume pc ← read s (fp-1) | none
        pure { s with pc, fp := saved }
      | 263 => do
        guard (a == -1 && b == -1 && c == 1)
        pure <| step s (← code[s.pc+1]?) 0
      | 518 | 2566 => do
        guard (b == -1 && c == 1)
        let delta ← code[s.pc+1]?
        if f == 518 then
          let scalar coeff 0 ← read s (ap+a) | none
          guard (coeff == 1 || coeff == s.width)
          pure <| step { s with tested := s.tested+1 } (if s.nonempty then delta else 2) 0
        else
          let side ← s.hint
          let t ← fresh s (ap+a) choice
          pure <| step { t with hint := none } (if side then delta else 2) 1
      | 1031 => do
        guard (a == -1 && b == -1 && c == 1)
        let delta ← code[s.pc+1]?
        if s.pc == alloc then
          guard (delta == 1)
          pure <| step (← fresh s ap (panicPtr 0)) 2 1
        else pure <| step s 2 delta
      | 16385 => do
        guard (read s (ap+b) == some (panicPtr 0) && c==0 && s.panicValue.isNone)
        let x ← read s (fp+a)
        pure <| step { s with panicValue := some x } 1 0
      | 16386 => do
        guard (read s (fp+b) == some (rc 0) && c==0 && s.check.isNone)
        let x ← read s (ap+a)
        pure <| step { s with check := some x } 1 0
      | 18434 => do
        guard (read s (fp+b) == some (ptr 0 0) && c==0 && s.nonempty)
        pure <| step (← fresh s (ap+a) element) 1 1
      | 18438 => do
        guard (b == -1 && c == 1)
        let n ← code[s.pc+1]?
        pure <| step (← fresh s (ap+a) (scalar 0 n)) 2 1
      | 18442 | 18450 => do
        guard (b == -1)
        let x ← read s (if f == 18442 then fp+c else ap+c)
        pure <| step (← fresh s (ap+a) x) 1 1
      | 18468 | 18469 | 18470 => do
        guard (c == 1)
        let n ← code[s.pc+1]?
        let dst := if f == 18469 then fp+a else ap+a
        let src := if f == 18470 then fp+b else ap+b
        pure <| step (← affine s dst src (scalar 0 n)) 2 1
      | 18473 | 18480 | 18482 => do
        let dst := if f == 18473 then fp+a else ap+a
        let src := if f == 18482 then fp+b else ap+b
        let x ← read s (if f == 18473 then fp+c else ap+c)
        pure <| step (← affine s dst src x) 1 1
      | 18500 => do
        guard (c == 1)
        pure <| step (← scale s (ap+a) (ap+b) (← code[s.pc+1]?)) 2 1
      | _ => none
    run code alloc count fuel next

end Image
