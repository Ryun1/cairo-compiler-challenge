-- Checked after Fusion.lean. Hints select a branch and never justify it.
namespace Fusion

theorem add_hint (a s m : Nat) (hm : m<R) (hs : a+s<R) :
    R ≤ ((a+s)%P + P - (m+1))%P ↔ a+s ≤ m := by
  have hp : R+R<P := by decide
  rw [Nat.mod_eq_of_lt (show a+s<P by omega)]
  by_cases h : a+s ≤ m
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    omega

theorem sub_hint (a s : Nat) (h : a+s<R) :
    (a+P-s)%P < R ↔ s ≤ a := by
  have hp : R+R<P := by decide
  by_cases valid : s ≤ a
  · rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega

-- The signed mathematical difference is represented by an integer in
-- the declared interval, even if the source would already have failed.
theorem all_prefixes (m a : Nat) (xs : List Nat) (ha : a ≤ m)
    (hs : ∀ x ∈ xs, x ≤ m) (size : (xs.length+1)*m < R) (k : Nat) :
    let ys := xs.take k
    let n := ys.length
    a+ys.sum ≤ (n+1)*m ∧ (n+1)*m < R ∧
    -((n*m : Nat):Int) ≤ (a:Int)-ys.sum ∧ (a:Int)-ys.sum ≤ m := by
  let ys := xs.take k
  have all : ∀ x ∈ ys, x ≤ m := fun x hx => hs x (List.mem_of_mem_take hx)
  have bound (l : List Nat) (h : ∀ x ∈ l, x ≤ m) : l.sum ≤ l.length*m := by
    induction l with
    | nil => simp
    | cons x rest ih =>
      simp only [List.sum_cons,List.length_cons,Nat.succ_mul]
      rw [Nat.add_comm (rest.length*m)]
      exact Nat.add_le_add (h x (by simp)) (ih fun v hv => h v (by simp [hv]))
  have small := Nat.mul_le_mul_right m (Nat.succ_le_succ (show ys.length ≤ xs.length by simp [ys]; omega))
  have le := bound ys all
  change a+ys.sum ≤ (ys.length+1)*m ∧ (ys.length+1)*m < R ∧
    -((ys.length*m : Nat):Int) ≤ (a:Int)-ys.sum ∧ (a:Int)-ys.sum ≤ m
  rw [Nat.succ_mul]
  change (ys.length+1)*m ≤ (xs.length+1)*m at small
  rw [Nat.succ_mul] at small
  omega

-- The successful path uses n checks in the original and one after
-- fusion. The materialization bound comes from the target policy.
theorem local_cost (n extra : Nat) (hn : 2 ≤ n) (he : extra ≤ 2) :
    n * extra + 3 < n * 4 ∧ n * extra + 2 ≤ n * 3 ∧ 1 < n := by
  have := Nat.mul_le_mul_left n he
  omega

#print axioms add_hint
#print axioms sub_hint
#print axioms all_prefixes
#print axioms local_cost
end Fusion
