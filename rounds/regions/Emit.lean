-- Used with Region.lean and the preceding fusion round's checked
-- directional-downcast and return template.
namespace Region
abbrev Code := List (Nat × Nat)

def operand (arity next idx : Nat) : String :=
  if idx < arity then Fusion.frame (arity+2-idx)
  else "[ap + -" ++ toString (next-idx) ++ "]"

def rows (arity next : Nat) : Code → List String
  | [] => []
  | (a,b)::rest =>
    Fusion.push (operand arity next a ++ " + " ++ operand arity next b)
      :: rows arity (next+1) rest

def render (w arity : Nat) (ops : Code) : List String :=
  rows arity arity ops ++ (Fusion.render true w (arity-1)).drop (arity-1)

def defined (next : Nat) : Code → Bool
  | [] => true
  | (a,b)::rest => a < next && b < next && defined (next+1) rest

-- The decoder accepts only a single add-and-push per row. Each output
-- becomes available to following rows under the index arity+row.
def run (xs : List Nat) : Code → List Nat
  | [] => []
  | (a,b)::rest =>
    let v := (xs[a]?.getD 0) + (xs[b]?.getD 0)
    v :: run (xs++[v]) rest

def bounded (m : Nat) : List Nat → Prop
  | [] => True
  | x::xs => x < m ∧ bounded m xs

def result : List Nat → Nat
  | [] => 0
  | [x] => x
  | _::y::ys => result (y::ys)

-- For each concrete source and actual decoded target the arithmetic
-- proof quantifies over all unsigned inputs, independent of the compiler.
def same (w : Nat) (xs : List Nat) (source emitted : Code) : Prop :=
  let old := run xs source
  let new := run xs emitted
  result old = result new ∧
  (bounded (2^w) old ↔ result new < 2^w) ∧ bounded R new

end Region
