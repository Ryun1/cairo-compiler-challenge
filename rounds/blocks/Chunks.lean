namespace Checked.Reduction

-- The hint is not trusted. In either branch one range check is required.
-- The u64 distance check and the positive width make the predicates disjoint.
def admitted (n k flag : Nat) : Prop :=
  if flag = 0 then (P - n + (k - 1)) % P < W else (n + P - k) % P < W

theorem branch_exact (n k flag : Nat) (hn : n < cap) (hk : 0 < k) (hw : k ≤ cap) :
    admitted n k flag ↔ (flag ≠ 0 ↔ k ≤ n) := by
  unfold admitted
  have hW : cap < W := by decide
  have hP : W + cap < P := by decide
  by_cases h : k ≤ n
  · have wrong : (P - n + (k - 1)) % P ≥ W := by
      rw [Nat.mod_eq_of_lt (by omega : P - n + (k - 1) < P)]
      omega
    have right : (n + P - k) % P < W := by
      rw [show n + P - k = n - k + P by omega,Nat.add_mod_right,Nat.mod_eq_of_lt (by omega)]
      omega
    split <;> omega
  · have wrong : (n + P - k) % P ≥ W := by
      rw [Nat.mod_eq_of_lt (by omega : n + P - k < P)]
      omega
    have right : (P - n + (k - 1)) % P < W := by
      rw [show P - n + (k - 1) = k - 1 - n + P by omega,Nat.add_mod_right,
          Nat.mod_eq_of_lt (by omega)]
      omega
    split <;> omega

theorem field_append (a : Nat) (xs ys : List Nat) :
    field a (xs ++ ys) = field (field a xs) ys := by
  induction xs generalizing a with
  | nil => rfl
  | cons x xs ih => simp only [List.cons_append,field,ih]

-- Only a successful, exact-width pop may consume elements. On failure
-- the whole remaining span feeds the scalar loop. The witness can be any
-- field representative, including noncanonical true values.
inductive Run (k : Nat) : Nat → List Nat → Nat → Prop
  | rest {a xs} : admitted xs.length k 0 → Run k a xs (field a xs)
  | group {a xs v flag} : flag ≠ 0 → admitted xs.length k flag →
      Run k (field a (xs.take k)) (xs.drop k) v → Run k a xs v

theorem run_exact (k : Nat) (hk : 0 < k) (hw : k ≤ cap) (a : Nat) (xs : List Nat) (v : Nat)
    (hn : xs.length < cap) (r : Run k a xs v) : field a xs = v := by
  induction r with
  | rest => rfl
  | @group a xs v flag nonzero gate _ ih =>
    have enough := ((branch_exact _ _ _ hn hk hw).mp gate).mp nonzero
    have take : (xs.take k).length = k := by simp [Nat.min_eq_left enough]
    have tail : (xs.drop k).length < cap := by simp only [List.length_drop]; omega
    have result := field_append a (xs.take k) (xs.drop k)
    rw [List.take_append_drop,ih tail] at result
    exact result

theorem run_exists (k : Nat) (hk : 0 < k) (hw : k ≤ cap) (a : Nat) (xs : List Nat)
    (hn : xs.length < cap) : Run k a xs (field a xs) := by
  by_cases enough : k ≤ xs.length
  · have tail : (xs.drop k).length < cap := by simp only [List.length_drop]; omega
    have ih := run_exists k hk hw (field a (xs.take k)) (xs.drop k) tail
    rw [← field_append,List.take_append_drop] at ih
    exact .group (by decide : 1 ≠ 0) ((branch_exact _ _ _ hn hk hw).mpr (by simp [enough])) ih
  · exact .rest ((branch_exact _ _ _ hn hk hw).mpr (by simp [enough]))
termination_by xs.length
decreasing_by simp only [List.length_drop]; omega

theorem linked (s e t elem a f g k v : Nat) (xs : List Nat)
    (hs : s < P) (he : e < P) (pop : Complete e s xs.length)
    (ht : width t) (widen : elem < t) (ha : a < t)
    (hx : ∀ x ∈ xs, x < elem) (ok : Gates t elem a (distance s e) f g)
    (go : fast f g) (hk : 0 < k) (hw : k ≤ cap) (r : Run k a xs v) :
    v < t ∧ source t a xs = some v := by
  have fits := (promote s e t elem a f g xs hs he pop ht widen ha hx ok).1 go
  have len := (length_iff _ _ _ hs he).mp pop
  have small : distance s e < cap := ((gates_exact _ _ _ _ _ _ ht widen ha (Nat.mod_lt _ (by decide)) ok).mp go).1
  rw [← len] at small
  have exact := run_exact _ hk hw _ _ _ small r
  obtain ⟨bound,eq,checked⟩ := fits xs [] (by simp)
  rw [← exact,eq]
  exact ⟨bound,checked⟩

#print axioms branch_exact
#print axioms run_exists
#print axioms linked
end Checked.Reduction
