/- Extensional model of the admitted, effect-free, immutable-copy shape.
   The gas model counts successful loop entries, not Cairo gas units. -/
namespace CopyProof

def body (acc : List α) : List α → List α
  | [] => acc
  | x :: xs => body (acc ++ [x]) xs

theorem tailEqualsAppend (acc xs : List α) :
    body acc xs = acc ++ xs := by
  induction xs generalizing acc with
  | nil => simp [body]
  | cons x xs ih => simp [body, ih]

theorem identity (xs : List α) : body [] xs = xs := by
  simp [tailEqualsAppend]

theorem observer (xs : List α) (k : List α → β) :
    k (body [] xs) = k xs := by rw [identity]

theorem repeated (xs : List α) (k : List α → List α → β) :
    k (body [] xs) (body [] (body [] xs)) = k xs xs := by simp [identity]

theorem prefixMatters (xs : List α) (x : α) : body [x] xs ≠ xs := by
  intro h
  have e := congrArg List.length h
  simp [tailEqualsAppend] at e

def window (data : List α) (start count : Nat) := (data.drop start).take count

theorem stable (left visible suffix extra : List α) :
    window (left ++ visible ++ suffix ++ extra) left.length visible.length =
      body [] visible := by
  simp [window, identity, List.append_assoc]

theorem element (xs : List α) (i : Nat) :
    (body [] xs)[i]? = xs[i]? := by rw [identity]

theorem hidden (left right xs : List α) :
    window (left ++ xs ++ right) left.length xs.length = xs := by
  simp [window, List.append_assoc]

def charged : Nat → List α → List α → Option (List α × Nat)
  | 0, _, _ => none
  | fuel + 1, acc, [] => some (acc, fuel)
  | fuel + 1, acc, x :: xs => charged fuel (acc ++ [x]) xs

theorem cost (xs acc : List α) (fuel : Nat) :
    charged fuel acc xs = if xs.length < fuel then
        some (acc ++ xs, fuel - xs.length - 1)
      else none := by
  induction xs generalizing acc fuel with
  | nil => cases fuel <;> simp [charged]
  | cons x xs ih =>
    cases fuel with
    | zero => simp [charged]
    | succ n => simp [charged, ih]

theorem sufficient (xs : List α) (fuel : Nat) (ok : xs.length < fuel) :
    (charged fuel [] xs).map Prod.fst = some xs := by simp [cost, ok]

theorem shortage (xs : List α) (fuel : Nat) (low : fuel ≤ xs.length) :
    charged fuel [] xs = none := by simp [cost, Nat.not_lt.mpr low]

theorem meteringObservable (xs : List α) (fuel : Nat) :
    charged fuel [] xs ≠ some (xs, fuel) := by
  rw [cost]
  split
  · simp
    omega
  · simp

theorem changedClone : ([2].map (· + 1)) ≠ body [] [2] := by decide
theorem reordered : [2, 3].reverse ≠ body [] [2, 3] := by decide

#print axioms tailEqualsAppend
#print axioms identity
#print axioms observer
#print axioms repeated
#print axioms prefixMatters
#print axioms stable
#print axioms element
#print axioms hidden
#print axioms cost
#print axioms sufficient
#print axioms shortage
#print axioms meteringObservable
#print axioms changedClone
#print axioms reordered

end CopyProof

namespace CopyProof

/- Metered code charges each entry, including the terminal empty one.
   Check the two RC guards independently of the comparison hint. -/
def P := 2^251 + 17 * 2^192 + 1
def R := 2^128
def minus (g cost : Nat) := if cost ≤ g then g - cost else P + g - cost

theorem paid (g cost : Nat) (hg : g < R) (hc : cost < R) :
    minus g cost < R ↔ cost ≤ g := by
  unfold minus P R at *
  split <;> omega

theorem rejected (g cost : Nat) (hg : g < R) (hc : cost < R) :
    g + (R - cost) < P ∧ (g + (R - cost) < R ↔ g < cost) := by
  unfold P R at *
  omega

def metered (cost : Nat) (acc : List α) (g : Nat) : List α → Option (List α × Nat)
  | [] => if cost ≤ g then some (acc, g - cost + cost + 700) else none
  | x :: xs => if cost ≤ g then metered cost (acc ++ [x]) (g-cost) xs else none

theorem exactCost (xs acc : List α) (cost g : Nat) :
    metered cost acc g xs = if cost * (xs.length + 1) ≤ g then
        some (acc ++ xs, g - cost * xs.length + 700)
      else none := by
  induction xs generalizing acc g with
  | nil =>
    by_cases h : cost ≤ g
    · simp [metered, h, Nat.sub_add_cancel h]
    · simp [metered, h]
  | cons x xs ih =>
    rw [metered]
    by_cases h : cost ≤ g
    · rw [ite_eq_left h, ih]
      simp only [List.length_cons, Nat.mul_succ, List.append_assoc, List.singleton_append]
      split <;> split
      · congr 3
        omega
      · omega
      · omega
      · rfl
    · rw [ite_eq_right h]
      have bad : ¬cost * ((x :: xs).length + 1) ≤ g := by rw [Nat.mul_succ]; omega
      rw [ite_eq_right bad]

theorem cellOrder (cells : α → List β) (xs acc : List α) :
    (body acc xs).flatMap cells = acc.flatMap cells ++ xs.flatMap cells := by
  simp [tailEqualsAppend]

theorem guard (width n : Nat) (size : width = 1 ∨ width = 2) (valid : n < 2^32) :
    width * n < P ∧ (width * n = 0 ↔ n = 0) := by
  unfold P
  rcases size with e|e <;> rw [e] <;> omega

#print axioms paid
#print axioms rejected
#print axioms exactCost
#print axioms cellOrder
#print axioms guard

end CopyProof
