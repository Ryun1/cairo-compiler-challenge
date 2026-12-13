/- A linearized schedule of statements. 'visit' is an arbitrary deterministic
   callback. A statement can cause an error, end the scan (retaining all
   unvisited work), or schedule nested work before the continuation. -/
namespace Tail

variable {α σ ε : Type}

def save (base : Nat) (rest pending : List α) : List α × List α :=
  if pending.isEmpty then
    if rest.length > base then ([], rest) else (rest, [])
  else
    ([], pending)

theorem split (n : Nat) (rest pending : List α) (inv : rest = [] ∨ pending = []) :
    (save n rest pending).1 ++ (save n rest pending).2 = rest ++ pending := by
  rcases inv with rfl | rfl
  · cases pending <;> simp [save]
  · simp only [save, List.isEmpty_nil, ↓reduceIte]
    split <;> simp

theorem moved (n k : Nat) :
    (if k > n then n else k) ≤ n := by split <;> omega

theorem retained (n k : Nat) (direct : ¬ k > n) :
    n + 1 + k ≤ 2 * n + 1 := by omega

inductive Choice (α : Type) (σ : Type)
  | stop (s : σ)
  | next (s : σ) (extra : List α)

abbrev Visit (α σ ε : Type) := σ → α → Except ε (Choice α σ)

def eager (visit : Visit α σ ε) : Nat → σ → List α → Except ε (σ × List α)
  | 0, s, xs => .ok (s, xs)
  | _ + 1, s, [] => .ok (s, [])
  | k + 1, s, x :: xs =>
    match visit s x with
    | .error e => .error e
    | .ok (.stop s') => .ok (s', xs)
    | .ok (.next s' extra) => eager visit k s' (extra ++ xs)

/- Consumption from a deferred cursor happens one statement at a time.
   A nested expansion goes before both parts of the saved continuation. -/
def deferred (visit : Visit α σ ε) : Nat → σ → Nat → List α → List α → Except ε (σ × List α)
  | 0, s, _, xs, ys => .ok (s, xs ++ ys)
  | _ + 1, s, _, [], [] => .ok (s, [])
  | k + 1, s, n, [], x :: ys =>
    match visit s x with
    | .error e => .error e
    | .ok (.stop s') => .ok (s', ys)
    | .ok (.next s' extra) => deferred visit k s' (n + 1) extra ys
  | k + 1, s, n, x :: xs, ys =>
    match visit s x with
    | .error e => .error e
    | .ok (.stop s') => .ok (s', xs ++ ys)
    | .ok (.next s' extra) =>
      let saved := save n xs []
      deferred visit k s' (n + 1) (extra ++ saved.1) (saved.2 ++ ys)

theorem simulate (visit : Visit α σ ε) (k : Nat) (s : σ) (n : Nat) (xs ys : List α) :
    deferred visit k s n xs ys = eager visit k s (xs ++ ys) := by
  induction k generalizing s n xs ys with
  | zero => simp [eager, deferred]
  | succ k ih =>
    cases xs with
    | nil =>
      cases ys with
      | nil => simp [eager, deferred]
      | cons x tail =>
        simp only [deferred, List.nil_append, eager]
        cases visit s x with
        | error => rfl
        | ok c => cases c <;> simp [ih]
    | cons x tail =>
      simp only [deferred, List.cons_append, eager]
      cases visit s x with
      | error => rfl
      | ok c =>
        cases c with
        | stop => rfl
        | next =>
          simp only [ih]
          have hs := split n tail [] (Or.inr rfl)
          simp only [List.append_nil] at hs
          rw [List.append_assoc, ← List.append_assoc (save n tail []).1, hs]

#print axioms split
#print axioms moved
#print axioms retained
#print axioms simulate
end Tail
