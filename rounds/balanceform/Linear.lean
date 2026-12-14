import Std

namespace Linear
-- A key names an immutable term or an SSA definition. During reverse
-- elimination a coefficient may collect contributions from many uses.
abbrev Term := Nat × Nat
abbrev Env := Nat → Nat

def dot (v : Env) (xs : List Term) := (xs.map (fun t => t.2 * v t.1)).sum

theorem expand (v : Env) (z x y k : Nat) (rest : List Term)
    (h : v z = v x + v y) :
    dot v ((z,k)::rest) = dot v ((x,k)::(y,k)::rest) := by
  simp [dot,h,Nat.mul_add,Nat.add_assoc]

theorem merge (v : Env) (x a b : Nat) (rest : List Term) :
    dot v ((x,a)::(x,b)::rest) = dot v ((x,a+b)::rest) := by
  simp [dot,Nat.add_mul,Nat.add_assoc]

-- A producer can be expanded after *all* its users have contributed.
-- This relation also permits doing it earlier, more than once.
inductive Schedule (v : Env) : List Term → List Term → Prop where
  | done : Schedule v xs xs
  | perm : xs.Perm ys → Schedule v ys zs → Schedule v xs zs
  | combine : Schedule v ((x,a+b)::rest) zs → Schedule v ((x,a)::(x,b)::rest) zs
  | visit : v z = v x + v y → Schedule v ((x,k)::(y,k)::rest) zs →
            Schedule v ((z,k)::rest) zs

theorem permute (v : Env) {xs ys : List Term} (h : xs.Perm ys) : dot v xs = dot v ys := by
  induction h with
  | nil => rfl
  | cons _ _ ih => simpa [dot] using ih
  | swap _ _ _ => simp [dot,Nat.add_left_comm]
  | trans _ _ a b => exact Eq.trans a b

theorem replay {v : Env} {xs ys : List Term} (s : Schedule v xs ys) : dot v xs = dot v ys := by
  induction s with
  | done => rfl
  | perm h _ ih =>
    rw [← ih]
    exact permute v h
  | combine _ ih => rw [merge,ih]
  | visit h _ ih => rw [expand _ _ _ _ _ _ h,ih]

theorem bound (v : Env) (xs : List Term)
    (hv : ∀ t ∈ xs, v t.1 < 2^128)
    (hw : (xs.map Prod.snd).sum ≤ 2^122) :
    dot v xs ≤ 2^250 := by
  have aux (ts : List Term) (h : ∀ t ∈ ts, v t.1 < 2^128) :
      dot v ts ≤ (ts.map Prod.snd).sum * 2^128 := by
    induction ts with
    | nil => simp [dot]
    | cons t ts ih =>
      simp only [dot,List.map_cons,List.sum_cons,Nat.add_mul]
      exact Nat.add_le_add (Nat.mul_le_mul_left t.2 (Nat.le_of_lt (h t (by simp))))
        (ih (fun a ha => h a (by simp [ha])))
  exact Nat.le_trans (aux xs hv) (Nat.le_trans (Nat.mul_le_mul_right _ hw) (by decide))

-- The opening entry is outside the debit map. This still works if an
-- amount happens to have exactly the same identifier as the opening.
theorem debit {v : Env} (opening : Nat) {xs ys : List Term} (s : Schedule v xs ys) :
    (if dot v xs ≤ v opening then some (v opening - dot v xs) else none) =
    (if dot v ys ≤ v opening then some (v opening - dot v ys) else none) := by
  rw [replay s]

#print axioms expand
#print axioms merge
#print axioms replay
#print axioms bound
#print axioms debit
end Linear
