-- Exact, sparse integer forms. This specification forgets the sorting
-- invariant and proves soundness independently of the order of the terms.
namespace Relations

abbrev Form := List (Nat × Int)
abbrev Env := Nat → Int

def eval (v : Env) : Form → Int
  | [] => 0
  | (i,c)::xs => c * v i + eval v xs

def update (x : Nat) (n : Int) : Form → Form
  | [] => [(x,n)]
  | (i,c)::xs =>
    if x = i then
      if c+n = 0 then xs else (i,c+n)::xs
    else if x < i then (x,n)::(i,c)::xs else (i,c)::update x n xs

theorem update_ok (v : Env) (x : Nat) (n : Int) (xs : Form) :
    eval v (update x n xs) = eval v xs + n * v x := by
  induction xs with
  | nil => simp [eval,update]
  | cons a xs ih =>
    obtain ⟨i,c⟩ := a
    rw [update]
    split
    · next eq =>
        subst i
        split
        · next zero =>
            have z : (c+n)*v x = 0 := by simp [zero]
            rw [Int.add_mul] at z
            rw [eval]
            omega
        · simp only [eval, Int.add_mul]; omega
    · split
      · simp only [eval]; omega
      · rw [eval,ih,eval]; omega

def merge (s : Int) (xs : Form) : Form → Form
  | [] => xs
  | (i,c)::ys => merge s (update i (s*c) xs) ys

theorem merge_ok (v : Env) (s : Int) (xs ys : Form) :
    eval v (merge s xs ys) = eval v xs + s * eval v ys := by
  induction ys generalizing xs with
  | nil => simp [eval,merge]
  | cons a ys ih =>
    obtain ⟨i,c⟩ := a
    rw [merge,ih,update_ok,eval,Int.mul_add,Int.mul_assoc,Int.add_assoc]

-- Every fact introduced by a successful uN add/sub is over integers.
-- A failed source operation has no success fact to transport.
def checked (top : Int) (z : Int) : Option Int :=
  if 0 ≤ z ∧ z ≤ top then some z else none

theorem record (v : Env) (x y : Form) (s top out : Int)
    (success : checked top (eval v x + s * eval v y) = some out) :
    eval v (merge s x y) = out := by
  rw [merge_ok]
  unfold checked at success
  split at success
  · exact Option.some.inj success
  · contradiction

-- The witness may be any available variable of the exact same type.
-- The earlier operations, their effects and failures remain untouched.
theorem reuse (v : Env) (x y existing : Form) (s top : Int)
    (eq : merge s x y = existing)
    (typed : 0 ≤ eval v existing ∧ eval v existing ≤ top) :
    checked top (eval v x + s * eval v y) = some (eval v existing) := by
  rw [← merge_ok,eq]
  simp [checked,typed]

theorem atom (v : Env) (i : Nat) : eval v [(i,1)] = v i := by simp [eval]

-- The final cancellation only applies on a successful prefix.
example : checked 255 (250+7) = none := by decide
example : checked 255 (250+7-7) = some 250 := by decide

#print axioms record
#print axioms reuse
end Relations
