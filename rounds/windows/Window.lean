/- Independent model of immutable checked reads. The source never
   modifies the view, so the i-th access is always relative to the
   original start. None denotes one shared rejection continuation. -/
namespace Window

def source {α : Type} (xs : List α) (start : Nat) : Nat → Option (List α)
  | 0 => some []
  | n+1 => do
    let x ← xs[start]?
    let tail ← source xs (start+1) n
    pure (x :: tail)

def target {α : Type} (xs : List α) (n : Nat) : Option (List α) :=
  if n ≤ xs.length then some (xs.take n) else none

theorem shift {α : Type} (xs : List α) (start n : Nat) :
    source xs start n = source (xs.drop start) 0 n := by
  induction n generalizing xs start with
  | zero => rfl
  | succ n ih =>
    rw [source, source, ih xs (start+1), ih (xs.drop start) 1]
    simp [List.drop_drop]

theorem complete {α : Type} (xs : List α) (n : Nat) :
    source xs 0 n = target xs n := by
  induction n generalizing xs with
  | zero => simp [source, target]
  | succ n ih =>
    cases xs with
    | nil => simp [source, target]
    | cons x xs =>
      rw [source, shift (x::xs) 1 n]
      simp [target, ih]
      split <;> rfl

theorem sameContinuation {α β : Type} (xs : List α) (i n : Nat)
    (next : Option (List α) → β) :
    next (source xs i n) = next (target (xs.drop i) n) := by
  rw [shift, complete]

theorem hiddenPrefix {α : Type} (hidden xs : List α) (n : Nat) :
    source (hidden ++ xs) hidden.length n = target xs n := by
  rw [shift, complete]
  simp

theorem short {α : Type} (xs : List α) (n : Nat) (h : xs.length < n) :
    source xs 0 n = none := by
  simp [complete, target, Nat.not_le.mpr h]

theorem exact {α : Type} (xs : List α) :
    source xs 0 xs.length = some xs := by
  simp [complete, target]

theorem extra {α : Type} (xs ys : List α) :
    source (xs ++ ys) 0 xs.length = some xs := by
  simp [complete, target]

/- The required bounds are measured in *cells*. Each typed array
   has length = size * count, including multi-cell elements. -/
theorem slot (size count i : Nat) (hs : 0 < size) :
    size*i < size*count ↔ i < count := Nat.mul_lt_mul_left hs

theorem fits (size count n : Nat) (hs : 0 < size) :
    size*n ≤ size*count ↔ n ≤ count := Nat.mul_le_mul_left_iff hs

theorem threshold (size count n : Nat) (hs : 0 < size) :
    (∀ i, i < n → size*i < size*count) ↔ size*n ≤ size*count := by
  simp only [slot _ _ _ hs, fits _ _ _ hs]
  constructor
  · intro all
    apply Nat.le_of_not_gt
    intro notLe
    have := all count (by omega)
    omega
  · intro bound i lt
    omega

theorem inFrame (i offset n size : Nat) (a : i < n) (b : offset < size) :
    size*i + offset < size*n := by
  have h := Nat.mul_le_mul_left size a
  rw [Nat.mul_succ] at h
  omega

theorem distinct (i j a b size : Nat) (order : i < j) (off : a < size) :
    size*i + a < size*j + b := by
  have := inFrame i a j size order off
  omega

def R : Int := 2^128
def P : Int := 2^251 + 17 * 2^192 + 1

/- Arithmetic justification of each independent range-check direction.
   No trust in the hint, no wraparound for the success witnesses. -/
theorem check (x y : Int) (hx : 0 ≤ x ∧ x < R) (hy : 0 ≤ y ∧ y < R) :
    (x-y)%P < R ↔ y ≤ x := by
  by_cases h : x < y
  · rw [← Int.add_mul_emod_self_right _ 1 P, Int.one_mul, Int.emod_eq_of_lt]
    all_goals unfold R P at * <;> omega
  · rw [Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> unfold R at * <;> omega

theorem nonempty (len : Int) (h : 0 ≤ len ∧ len < R) :
    len%P ≠ 0 ↔ 0 < len := by
  rw [Int.emod_eq_of_lt]
  all_goals (try unfold P at *) <;> unfold R at * <;> omega

theorem getHit (i len : Int) (a : 0 ≤ i ∧ i+1 < R) (b : 0 ≤ len ∧ len < R) :
    (len-i-1)%P < R ↔ i < len := by
  rw [show len-i-1 = len-(i+1) by omega, check len _ b (by omega)]
  omega

theorem getMiss (i len : Int) (a : 0 ≤ i ∧ i+1 < R) (b : 0 ≤ len ∧ len < R) :
    (i-len)%P < R ↔ len ≤ i := check i len (by omega) b

theorem multiHit (cut len : Int) (a : 0 < cut ∧ cut < R) (b : 0 ≤ len ∧ len < R) :
    (len-cut)%P < R ↔ cut ≤ len := check len cut b (by omega)

theorem multiMiss (cut len : Int) (a : 0 < cut ∧ cut < R) (b : 0 ≤ len ∧ len < R) :
    (cut-1-len)%P < R ↔ len < cut := by
  rw [check _ len (by omega) b]
  omega

#print axioms shift
#print axioms complete
#print axioms sameContinuation
#print axioms hiddenPrefix
#print axioms short
#print axioms exact
#print axioms extra
#print axioms slot
#print axioms fits
#print axioms threshold
#print axioms inFrame
#print axioms distinct
#print axioms check
#print axioms nonempty
#print axioms getHit
#print axioms getMiss
#print axioms multiHit
#print axioms multiMiss
end Window
