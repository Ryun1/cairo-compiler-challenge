-- Concatenate after ../induction/Guard.lean.
namespace Partition
open Guard

-- The high branch of bounded_int_constrain adds -b in the field.
-- A directional downcast instead checks x = r + b in the field.
-- These are equivalent for canonical range-check witnesses.
def certificate (low : Bool) (x b r : Nat) : Prop :=
  r < R ∧ if low then r = (x + (R-b)) % P else r = (x + P - b) % P

theorem equivalent (low : Bool) (x b r : Nat) (hx : x < R) (hb : b ≤ R) :
    certificate low x b r ↔ cert low x b r := by
  have hp : R+R < P := by decide
  cases low
  · rw [split_exact false x b r hx hb]
    simp [certificate]
    by_cases h : x < b
    · rw [Nat.mod_eq_of_lt (by omega)]
      omega
    · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)]
      omega
  · rfl

-- The labels in the emitted low and high branches describe values.
-- The input condition may have its literal on either side.
theorem reversed (x k : Nat) : (k < x) ↔ ¬x < k+1 := by omega

-- x - sub + add models the two separately checked source operations.
-- A return literal uses no arithmetic. Both certificate encodings are
-- allowed, independently at each node of a decision tree.
inductive Tree
  | literal (n : Nat)
  | affine (sub add : Nat)
  | branch (two : Bool) (boundary : Nat) (low high : Tree)

def safe (limit lo hi : Nat) : Tree → Prop
  | .literal n => n ≤ limit
  | .affine a b => a ≤ lo ∧ hi-a+b ≤ limit
  | .branch _ k l h => lo < k ∧ k ≤ hi ∧ safe limit lo (k-1) l ∧ safe limit k hi h

def run (x : Nat) : Tree → Nat
  | .literal n => n
  | .affine a b => x-a+b
  | .branch _ k l h => if x < k then run x l else run x h

def accepts (x y : Nat) : Tree → Prop
  | .literal n => y = n
  | .affine a b => ∃ t, t < P ∧ x = (t+a)%P ∧ y = (t+b)%P
  | .branch two k l h => ∃ side r,
      (if two then certificate else cert) side x k r ∧
      (if side then accepts x y l else accepts x y h)

theorem arithmetic (x y a b limit : Nat) (hx : x ≤ limit) (ha : a ≤ x)
    (hb : x-a+b ≤ limit) (small : limit < R) :
    accepts x y (.affine a b) ↔ y = x-a+b := by
  have hp : R+R < P := by decide
  constructor
  · rintro ⟨t,ht,h,hy⟩
    have he : t+a=x := by
      by_cases hv : t+a < P
      · rw [Nat.mod_eq_of_lt hv] at h
        omega
      · rw [Nat.mod_eq_sub_mod (by omega), Nat.mod_eq_of_lt (by omega)] at h
        omega
    rw [Nat.mod_eq_of_lt (by omega)] at hy
    omega
  · intro h
    exact ⟨x-a,by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega,
           by rw [Nat.mod_eq_of_lt (by omega)]; omega⟩

theorem exact_tree (t : Tree) (limit lo hi x y : Nat) (hx : lo ≤ x ∧ x ≤ hi)
    (hh : hi ≤ limit) (small : limit < R) (ok : safe limit lo hi t) :
    accepts x y t ↔ y = run x t ∧ y ≤ limit := by
  induction t generalizing lo hi with
  | literal n =>
    simp only [safe] at ok
    simp only [accepts, run]
    omega
  | affine a b =>
    simp only [safe] at ok
    rw [arithmetic x y a b limit (by omega) (by omega) (by omega) small]
    simp only [run]
    omega
  | branch two k l h il ih =>
    obtain ⟨a,b,sl,sh⟩ := ok
    have selected (side : Bool) (r : Nat) :
        (if two then certificate else cert) side x k r ↔
        (side = true ↔ x < k) ∧ r = (if side then x+(R-k) else x-k) := by
      cases two
      · exact split_exact side x k r (by omega) (by omega)
      · exact (equivalent side x k r (by omega) (by omega)).trans
          (split_exact side x k r (by omega) (by omega))
    simp only [accepts,selected,run]
    by_cases test : x < k
    · have eq := il lo (k-1) (by omega) (by omega) sl
      simp [test,eq]
    · have eq := ih k hi (by omega) hh sh
      simp [test,eq]

theorem exists_tree (t : Tree) (limit lo hi x : Nat) (hx : lo ≤ x ∧ x ≤ hi)
    (hh : hi ≤ limit) (small : limit < R) (ok : safe limit lo hi t) :
    accepts x (run x t) t := by
  rw [exact_tree t limit lo hi x _ hx hh small ok]
  refine ⟨rfl, ?_⟩
  induction t generalizing lo hi with
  | literal n => exact ok
  | affine a b =>
    simp only [safe] at ok
    simp only [run]
    omega
  | branch two k l h il ih =>
    obtain ⟨a,b,sl,sh⟩ := ok
    simp only [run]
    split
    · exact il lo (k-1) (by omega) (by omega) sl
    · exact ih k hi (by omega) hh sh

#print axioms equivalent
#print axioms reversed
#print axioms exact_tree
#print axioms exists_tree
end Partition
