import Std

namespace LastEdge

-- Per-target view of the goto schedule. Only earlier uses need copies.
-- The final use is allowed to consume the cached state. A conservatively
-- high count can retain the value without affecting any read.
variable {A B : Type}

def remaining (bound : Nat) (cached : Option A) : List (A → B) → Option (List B)
  | [] => some []
  | f::fs => do
    let some a := cached | none
    guard (0 < bound)
    let later ← remaining (bound - 1) (if bound == 1 then none else cached) fs
    return f a :: later

theorem reads (fs : List (A → B)) (a : A) (n : Nat) (h : fs.length ≤ n) :
    remaining n (some a) fs = some (fs.map (fun f => f a)) := by
  induction fs generalizing n with
  | nil => rfl
  | cons f fs ih =>
    simp only [List.length_cons] at h
    have pos : 0 < n := by omega
    by_cases last : n = 1
    · have : fs = [] := List.eq_nil_of_length_eq_zero (by omega)
      subst fs
      subst n
      rfl
    · have ne : (n == 1) = false := by simp [last]
      simp [remaining, guard, ne, pos, ih (n-1) (by omega)]

def copies : Nat → Nat → Nat
  | _, 0 => 0
  | n, m+1 => (if n = 1 then 0 else 1) + copies (n-1) m

theorem exact_count (m : Nat) : copies m m = m-1 := by
  induction m with
  | zero => rfl
  | succ m ih =>
    rw [copies, Nat.add_sub_cancel, ih]
    split <;> omega

theorem conservative (m n : Nat) (h : m < n) : copies n m = m := by
  induction m generalizing n with
  | zero => rfl
  | succ m ih =>
    rw [copies, ih (n-1) (by omega)]
    split <;> omega

-- Arms do not share their target with a goto. For any reachable
-- schedule visiting each source once, counting all goto edges is
-- an upper bound, including predecessors outside that schedule.
theorem upper {T : Type} [DecidableEq T] (dst : T) (used allEdges : List T)
    (h : ∃ xs, used.Sublist xs ∧ xs.Perm allEdges) : used.count dst ≤ allEdges.count dst := by
  obtain ⟨xs,hx,perm⟩ := h
  rw [← perm.count_eq dst]
  exact List.Sublist.count_le dst hx

#print axioms reads
#print axioms exact_count
#print axioms conservative
#print axioms upper
end LastEdge
