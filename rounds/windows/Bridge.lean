/- Connect the symbolic cells checked by Replay to the arithmetic guards.
   All static element counts and widths are open variables. -/
namespace Bridge
open Replay Window

def checkCell (len : Int) : Cell → Prop
  | .val a b => (a*len+b)%P < R
  | _ => False

def feasible (len : Int) (r : Result) : Prop :=
  (match r.nonempty with
    | none => True
    | some b => (len%P ≠ 0 ↔ b = true)) ∧
  ∀ x ∈ r.checks, checkCell len x

theorem grouped (count n size : Nat)
    (s : 0 < size) (a : 0 < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (outcome true n size n) ↔ n ≤ count := by
  have h : 0 < (n : Int)*size := Int.mul_pos (by omega) (by omega)
  simp [feasible, outcome, checkCell]
  rw [← Int.sub_eq_add_neg, multiHit _ _ ⟨h,small⟩ ⟨Int.mul_nonneg (by omega) (by omega),fit⟩]
  exact_mod_cast Nat.mul_le_mul_right_iff s

theorem groupedMiss (count n size : Nat)
    (s : 0 < size) (a : 0 < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (outcome true n size 0) ↔ count < n := by
  have h : 0 < (n : Int)*size := Int.mul_pos (by omega) (by omega)
  simp [feasible, outcome, checkCell, Ne.symm (Nat.ne_of_gt a)]
  rw [Int.add_comm, ← Int.sub_eq_add_neg, multiMiss _ _ ⟨h,small⟩ ⟨Int.mul_nonneg (by omega) (by omega),fit⟩]
  exact_mod_cast Nat.mul_lt_mul_right s

theorem first (count size : Nat) (s : 0 < size) (fit : (count : Int)*size < R) :
    ((count : Int)*size)%P ≠ 0 ↔ 0 < count := by
  rw [nonempty _ ⟨Int.mul_nonneg (by omega) (by omega),fit⟩]
  exact_mod_cast Nat.mul_pos_iff_of_pos_right s

theorem point (count i n size : Nat)
    (s : 0 < size) (a : i < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    checkCell (count*size) (.val 1 (-(i*(size : Int))-1)) ↔ i < count := by
  have lt := (Nat.mul_lt_mul_right s).mpr a
  simp only [checkCell, Int.one_mul]
  rw [← Int.add_sub_assoc, ← Int.sub_eq_add_neg, getHit _ _ ⟨by omega,by omega⟩ ⟨Int.mul_nonneg (by omega) (by omega),fit⟩]
  exact_mod_cast Nat.mul_lt_mul_right s

theorem pointMiss (count i n size : Nat)
    (s : 0 < size) (a : i < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    checkCell (count*size) (.val (-1) (i*(size : Int))) ↔ count ≤ i := by
  have lt := (Nat.mul_lt_mul_right s).mpr a
  simp only [checkCell, Int.neg_one_mul]
  rw [Int.add_comm, ← Int.sub_eq_add_neg, getMiss _ _ ⟨by omega,by omega⟩ ⟨Int.mul_nonneg (by omega) (by omega),fit⟩]
  exact_mod_cast Nat.mul_le_mul_right_iff s

theorem chain (count k n size : Nat)
    (s : 0 < size) (a : k ≤ n) (p : 0 < k)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    (0 < count ∧ ∀ i : Nat, i < k-1 →
      checkCell (count*size) (.val 1 (-((i+1)*(size : Int))-1))) ↔ k ≤ count := by
  constructor
  · intro ⟨b,all⟩
    apply Nat.le_of_not_gt
    intro bad
    have h := all (count-1) (by omega)
    have : count-1+1 < count := (point count (count-1+1) n size s (by omega) small fit).mp (by simpa using h)
    omega
  · intro ok
    refine ⟨by omega, ?_⟩
    intro i hi
    have := (point count (i+1) n size s (by omega) small fit).mpr (by omega)
    simpa using this

theorem oldHit (count n size : Nat)
    (s : 0 < size) (a : 0 < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (outcome false n size n) ↔ n ≤ count := by
  simp [feasible, outcome, first count size s fit, Nat.ne_of_gt a]
  exact chain count n n size s (by omega) a small fit

theorem oldMiss (count k n size : Nat)
    (s : 0 < size) (a : k < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    feasible (count*size) (outcome false n size k) ↔ count = k := by
  by_cases h : k = 0
  · subst k
    simp [feasible, outcome, first count size s fit]
  simp [feasible, outcome, first count size s fit, Nat.ne_of_lt a, h, or_imp, forall_and]
  rw [← and_assoc, chain count k n size s (by omega) (by omega) small fit,
      pointMiss count k n size s a small fit]
  omega

theorem sameHit (count n size : Nat)
    (s : 0 < size) (a : 0 < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    (feasible (count*size) (outcome false n size n) ↔
      feasible (count*size) (outcome true n size n)) ∧
      (outcome false n size n).value = (outcome true n size n).value := by
  rw [grouped count n size s a small fit, oldHit count n size s a small fit]
  exact ⟨Iff.rfl,rfl⟩

theorem sameMiss (count n size : Nat)
    (s : 0 < size) (a : 0 < n)
    (small : (n : Int)*size < R) (fit : (count : Int)*size < R) :
    (∃ k, k < n ∧ feasible (count*size) (outcome false n size k) ∧
      (outcome false n size k).value = (outcome true n size 0).value) ↔
      feasible (count*size) (outcome true n size 0) := by
  rw [groupedMiss count n size s a small fit]
  constructor
  · intro ⟨k,b,h,_⟩
    rw [oldMiss count k n size s b small fit] at h
    omega
  · intro h
    refine ⟨count,h,(oldMiss count count n size s h small fit).mpr rfl,?_⟩
    simp [outcome, output, Nat.ne_of_lt h, Ne.symm (Nat.ne_of_gt a)]

#print axioms grouped
#print axioms groupedMiss
#print axioms first
#print axioms point
#print axioms pointMiss
#print axioms chain
#print axioms oldHit
#print axioms oldMiss
#print axioms sameHit
#print axioms sameMiss
end Bridge
