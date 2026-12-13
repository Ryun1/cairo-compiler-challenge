import Std

namespace Pair

-- State includes the current values of every threaded parameter. Each call
-- to step can log events, fail or return. Fuel bounds original iterations.
variable {S R E : Type}
abbrev Step (S R E : Type) := S → List E × Sum R S
abbrev Outcome (E R : Type) := List E × Option R

def prependEvents (xs : List E) (o : Outcome E R) : Outcome E R := (xs ++ o.1, o.2)

def run (step : Step S R E) : Nat → S → Outcome E R
  | 0, _ => ([], none)
  | n+1, s =>
    match step s with
    | (xs, .inl r) => (xs, some r)
    | (xs, .inr t) => prependEvents xs (run step n t)

def paired (step : Step S R E) : Nat → S → Outcome E R
  | 0, _ => ([], none)
  | 1, s => run step 1 s
  | n+2, s =>
    match step s with
    | (xs, .inl r) => (xs, some r)
    | (xs, .inr t) =>
      match step t with
      | (ys, .inl r) => (xs ++ ys, some r)
      | (ys, .inr u) => prependEvents (xs ++ ys) (paired step n u)

theorem ordered (step : Step S R E) (fuel : Nat) (s : S) :
    paired step fuel s = run step fuel s := by
  induction fuel using Nat.strongRecOn generalizing s with
  | ind n ih =>
    match n with
    | 0 | 1 => rfl
    | k+2 =>
      rw [paired,run]
      cases first : step s with
      | mk xs next =>
        cases next with
        | inl r => rfl
        | inr t =>
          simp only [run]
          cases second : step t with
          | mk ys next =>
            cases next with
            | inl r => rfl
            | inr u => simp [prependEvents,ih k (by omega) u]

#print axioms ordered
end Pair
