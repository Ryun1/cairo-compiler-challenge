namespace Balance
open Checked.Reduction Checked.Difference

-- None denotes the single common failure continuation. No partial
-- balance is observed on that edge.
def debit : Nat → List Nat → Option Nat
  | x, [] => some x
  | x, d::ds => if d ≤ x then debit (x-d) ds else none

theorem prefixes (x : Nat) (ds : List Nat) :
    debit x ds = if ds.sum ≤ x then some (x-ds.sum) else none := by
  induction ds generalizing x with
  | nil => simp [debit]
  | cons d ds ih =>
    simp only [debit,ih,List.sum_cons]
    by_cases fit : d + ds.sum ≤ x
    · simp [fit,show d ≤ x by omega,show ds.sum ≤ x-d by omega,Nat.sub_sub]
    · by_cases first : d ≤ x
      · simp [fit,first,show ¬ds.sum ≤ x-d by omega]
      · simp [fit,first]

-- No assumption about the honesty of intermediate difference witnesses.
def Chain : Nat → List Nat → Nat → Prop
  | x, [], v => v=x
  | x, d::ds, v => ∃ z, (z<P ∧ x=(z+d)%P) ∧ Chain z ds v

theorem difference (x v : Nat) (ds : List Nat) (hx : x<P) (hd : ds.sum<P) :
    Chain x ds v ↔ v = sub x ds.sum := by
  induction ds generalizing x with
  | nil => simp [Chain,sub]
  | cons d ds ih =>
    rw [List.sum_cons] at hd
    have h : d<P := by omega
    have hz := ((recover x d (sub x d) hx h).mpr rfl).1
    simp only [Chain,recover x d _ hx h,exists_eq_left,ih _ hz (by omega),List.sum_cons]
    unfold sub
    repeat' split
    all_goals omega

def Path (x : Nat) (ds : List Nat) (out : Option Nat) :=
  ∃ v flag, Chain x ds v ∧ permits W v flag ∧ out = if flag=0 then none else some v

theorem exact (x : Nat) (ds : List Nat) (hx : x<W)
    (h : ds.sum ≤ 2^250) (out : Option Nat) :
    Path x ds out ↔ out = debit x ds := by
  have hp : 2^250 + W < P := by decide
  have hv : sub x ds.sum < P := by unfold sub; split <;> omega
  unfold Path
  simp only [difference x _ ds (by omega) (by omega), prefixes]
  constructor
  · rintro ⟨v,flag,rfl,allowed,rfl⟩
    have hf := (admissible W _ flag (Or.inr rfl) hv).mp allowed
    by_cases hle : ds.sum ≤ x
    · simp [sub,hle] at hf
      simp [sub,hle,show flag ≠ 0 by omega]
    · simp [sub,hle] at hf
      simp [hle,show flag = 0 by omega]
  · intro ok
    refine ⟨sub x ds.sum,if ds.sum ≤ x then 1 else 0, rfl,?_, ?_⟩
    · apply (admissible W _ _ (Or.inr rfl) hv).mpr
      unfold sub
      repeat' split
      all_goals omega
    · rw [ok]
      unfold sub
      by_cases hle : ds.sum ≤ x <;> simp [hle]

theorem limit (ds : List Nat) (hn : ds.length ≤ 2^122)
    (hs : ∀ d ∈ ds, d < W) : ds.sum ≤ 2^250 := by
  have bound (xs : List Nat) (h : ∀ x ∈ xs, x < W) : xs.sum ≤ xs.length * W := by
    induction xs with
    | nil => simp
    | cons x xs ih =>
      have := ih (fun d hd => h d (by simp [hd]))
      have := h x (by simp)
      rw [List.sum_cons,List.length_cons,Nat.add_mul]
      omega
  exact Nat.le_trans (bound ds hs) (Nat.le_trans (Nat.mul_le_mul_right W hn) (by decide))

#print axioms prefixes
#print axioms difference
#print axioms exact
#print axioms limit
end Balance
