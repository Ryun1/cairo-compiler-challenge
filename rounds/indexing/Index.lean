-- The element type may occupy any number of cells. The array is immutable.
-- Failure may observe the world, abort, return a fallback, or return normally.
namespace Index
variable {A W R : Type}

def guarded (xs : List A) (i : Nat) (w : W) (found : A → W → R)
    (outer inner : W → R) : R :=
  if i < xs.length then
    match xs[i]? with
    | some x => found x w
    | none => inner w
  else outer w

def fused (xs : List A) (i : Nat) (w : W) (found : A → W → R)
    (outer : W → R) : R :=
  match xs[i]? with
  | some x => found x w
  | none => outer w

theorem equivalent (xs : List A) (i : Nat) (w : W) (found : A → W → R)
    (outer inner : W → R) : guarded xs i w found outer inner = fused xs i w found outer := by
  by_cases h : i < xs.length
  · simp [guarded, fused, h]
  · simp [guarded, fused, h]

-- A simple u32 specification of subtraction, whose two branches are
-- respectively Result::Ok and Result::Err. The returned value is dead.
def underflow (i n : Nat) := i + 2^32 - n < 2^32

theorem guard (i n : Nat) (_hi : i < 2^32) (_hn : n < 2^32) :
    underflow i n ↔ i < n := by
  unfold underflow
  omega

-- Why two equal lengths or the same input type do not identify the snapshot.
example : fused [1] 0 () (fun v _ => v) (fun _ => 0) ≠
          fused [2] 0 () (fun v _ => v) (fun _ => 0) := by decide
example : fused [1,2] 0 () (fun v _ => v) (fun _ => 0) ≠
          fused [1,2] 1 () (fun v _ => v) (fun _ => 0) := by decide
end Index
