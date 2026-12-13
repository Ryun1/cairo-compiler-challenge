-- Loaded after Region.lean, Wide.lean and Guards.lean. All sums and
-- products in the source specification are mathematical integers.
namespace Word
open Region Wide
abbrev M := R*R

-- Two lifted programs have the same edges as the original graph, and
-- each leaf decomposes into the low and high halves of a source word.
inductive Parts : Arg → Arg → Arg → Prop where
  | leaf (lo hi : Nat) : Parts (.input (lo+R*hi)) (.input lo) (.input hi)
  | prior (i : Nat) : Parts (.prior i) (.prior i) (.prior i)

structure Plan (src lo hi : Graph) : Prop where
  limit : src.limit = M-1
  low : Capped lo
  high : Capped hi
  loRoot : lo.root = src.root
  hiRoot : hi.root = src.root
  left : ∀ i ≤ src.root, Parts (src.left i) (lo.left i) (hi.left i)
  right : ∀ i ≤ src.root, Parts (src.right i) (lo.right i) (hi.right i)
  semantics : ∀ i ≤ src.root,
    src.val i = Arg.eval src.val (src.left i) + Arg.eval src.val (src.right i)

variable {src lo hi : Graph}

theorem reconstruct (ok : Plan src lo hi) (i : Nat) (h : i ≤ src.root) :
    src.val i = lo.val i + R*hi.val i := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    have atLo : i ≤ lo.root := by rw [ok.loRoot]; exact h
    have atHi : i ≤ hi.root := by rw [ok.hiRoot]; exact h
    have arg (a b c : Arg) (parts : Parts a b c) (safe : Arg.safe lo.limit i b) :
        Arg.eval src.val a = Arg.eval lo.val b + R * Arg.eval hi.val c := by
      cases parts with
      | leaf => rfl
      | prior j =>
        have hj : j < i := safe
        exact ih j hj (by omega)
    rw [ok.semantics _ h, arg _ _ _ (ok.left _ h) (ok.low.lhs _ atLo),
        arg _ _ _ (ok.right _ h) (ok.low.rhs _ atLo),
        ok.low.semantics _ atLo, ok.high.semantics _ atHi, Nat.mul_add]
    exact Nat.add_add_add_comm _ _ _ _

theorem contributes (ok : Plan src lo hi) (i : Nat) (h : i ≤ src.root) :
    src.val i ≤ src.val src.root := by
  have a := Wide.dominates lo ok.low.toClosed lo.root i (by rwa [ok.loRoot]) (by omega)
  have b := Wide.dominates hi ok.high.toClosed hi.root i (by rwa [ok.hiRoot]) (by omega)
  rw [ok.loRoot] at a
  rw [ok.hiRoot] at b
  rw [reconstruct ok i h, reconstruct ok _ (Nat.le_refl _)]
  exact Nat.add_le_add a (Nat.mul_le_mul_left R b)

theorem first_error (ok : Plan src lo hi) (i : Nat) (h : i ≤ src.root)
    (fails : M ≤ src.val i) : M ≤ src.val src.root :=
  Nat.le_trans fails (contributes ok i h)

theorem source_result (ok : Plan src lo hi) :
    checked src src.root =
      if src.val src.root < M then some (src.val src.root) else none := by
  have limit := ok.limit
  have large : 0 < M := by decide
  split
  · exact accepted src src.root (fun i h => Nat.le_trans (contributes ok i h) (by omega))
  · generalize src.root = n at *
    cases n with
    | zero => simp only [checked]; rw [ite_eq_right (by omega)]
    | succ n =>
      rw [checked]
      cases checked src n <;> simp only <;> first | rfl | rw [ite_eq_right (by omega)]

-- Retain both split limbs, unlike a checked downcast. A narrow success
-- injects a zero carry. On the wide branch the hinted quotient and
-- remainder are constrained by all three range checks.
def LowSplit (y q r : Nat) : Prop :=
  (q=0 ∧ r=y ∧ y<R) ∨
  (q < R ∧ r < R ∧ y=(q*R+r)%P ∧
   (if q=H then (r+(R-1))%P else (q+(R-H))%P) < R ∧ q ≠ 0)

theorem low_exact (y q r : Nat) (hy : y < P) :
    LowSplit y q r ↔ y = q*R+r ∧ r < R := by
  have hp : R+R < P := by decide
  have hh : H < R := by decide
  have prime : P = H*R+1 := by decide
  constructor
  · rintro (⟨zero,e,h⟩|⟨hq,hr,e,guard,_⟩)
    · simp [zero,e,h]
    · rw [Nat.mod_eq_of_lt (show r+(R-1)<P by omega),
          Nat.mod_eq_of_lt (show q+(R-H)<P by omega)] at guard
      have safe : q*R+r < P := by
        split at guard <;> simp only [R,H,P,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd,Nat.reduceSub] at * <;> omega
      exact ⟨by rwa [Nat.mod_eq_of_lt safe] at e, hr⟩
  · rintro ⟨e,hr⟩
    by_cases zero : q=0
    · left
      simp [zero] at e
      exact ⟨zero,e.symm,by omega⟩
    · right
      have hq : q ≤ H := by simp only [R,H,P,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd] at *; omega
      exact ⟨by omega,hr,by rw [← e,Nat.mod_eq_of_lt hy],
        by split <;> rw [Nat.mod_eq_of_lt (by omega)] <;>
          simp only [R,H,P,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd,Nat.reduceSub] at * <;> omega,zero⟩

theorem carry_safe (g : Graph) (ok : Capped g) :
    g.val g.root ≤ 2^122*(R-1) :=
  Nat.le_trans (no_wrap g ok _ (Nat.le_refl _)).1
    (Nat.mul_le_mul_right _ (ok.cap _ (Nat.le_refl _)))

theorem adjusted (ok : Plan src lo hi) (q r : Nat) (split : LowSplit (lo.val lo.root) q r) :
    q < 2^122 ∧ hi.val hi.root+q < P ∧
    src.val src.root = (hi.val hi.root+q)*R+r ∧ r < R := by
  obtain ⟨low,small⟩ := (low_exact _ _ _ (no_wrap lo ok.low _ (Nat.le_refl _)).2).mp split
  have a := carry_safe lo ok.low
  have b := carry_safe hi ok.high
  have carry : q < 2^122 := by simp only [R,Nat.reducePow,Nat.reduceSub,Nat.reduceMul] at *; omega
  have limit : 2^122*(R-1)+2^122 < P := by decide
  refine ⟨carry,by omega,?_,small⟩
  rw [reconstruct ok _ (Nat.le_refl _), ← ok.loRoot, low, ok.loRoot, ok.hiRoot, Nat.add_mul, Nat.mul_comm R]
  omega

-- A valid low split always exists using Euclidean division. Any
-- satisfying hint must give exactly this quotient and remainder.
theorem low_exists (y : Nat) (hy : y < P) : LowSplit y (y/R) (y%R) := by
  rw [low_exact _ _ _ hy]
  exact ⟨by rw [Nat.mul_comm,Nat.add_comm]; exact (Nat.mod_add_div y R).symm,
         Nat.mod_lt y (by decide)⟩

theorem low_unique (y q r : Nat) (hy : y < P) (split : LowSplit y q r) :
    q = y/R ∧ r = y%R := by
  obtain ⟨e,small⟩ := (low_exact _ _ _ hy).mp split
  simp only [R,Nat.reducePow] at *
  omega

def run (l h : Nat) (out : Option Nat) : Prop :=
  ∃ q r upper, LowSplit l q r ∧ Split ((h+q)%P) upper ∧
    out = upper.map (fun x => x*R+r)

theorem finish (ok : Plan src lo hi) (q r : Nat)
    (low : LowSplit (lo.val lo.root) q r) (upper : Option Nat)
    (high : Split ((hi.val hi.root+q)%P) upper) :
    upper.map (fun x => x*R+r) = checked src src.root := by
  obtain ⟨_,small,e,bound⟩ := adjusted ok _ _ low
  rw [Nat.mod_eq_of_lt small, split_spec _ small] at high
  rw [source_result ok,e,high]
  have fits : (hi.val hi.root+q)*R+r < M ↔ hi.val hi.root+q < R := by
    simp only [M,R,Nat.reducePow,Nat.reduceMul] at *
    omega
  simp only [fits]
  split <;> rfl

-- Exact result for all field executions of both arithmetic streams,
-- for all orderings and shared DAGs covered by Plan, even when a
-- source addition would have failed before the final operation.
theorem sound_complete (ok : Plan src lo hi) (l h : Nat → Nat)
    (low : FieldRun lo l) (high : FieldRun hi h) (out : Option Nat) :
    run (l lo.root) (h hi.root) out ↔ out = checked src src.root := by
  rw [exact_field lo ok.low l low _ (Nat.le_refl _),
      exact_field hi ok.high h high _ (Nat.le_refl _)]
  constructor
  · rintro ⟨q,r,upper,ls,hs,e⟩
    exact e.trans (finish ok q r ls upper hs)
  · intro eq
    let y := lo.val lo.root
    let q := y/R
    let r := y%R
    have ls : LowSplit y q r := low_exists _ (no_wrap lo ok.low _ (Nat.le_refl _)).2
    have small := (adjusted ok q r ls).2.1
    let upper := if hi.val hi.root+q < R then some (hi.val hi.root+q) else none
    have hs : Split ((hi.val hi.root+q)%P) upper := by
      rw [Nat.mod_eq_of_lt small, split_spec _ small]
    exact ⟨q,r,upper,ls,hs,eq.trans (finish ok q r ls upper hs).symm⟩

theorem continuation {α : Type} (failure : α) (success : Nat → α)
    (ok : Plan src lo hi) (l h : Nat → Nat) (low : FieldRun lo l) (high : FieldRun hi h)
    (out : Option Nat) (compiled : run (l lo.root) (h hi.root) out) :
    resume failure success out = resume failure success (checked src src.root) := by
  rw [(sound_complete ok l h low high out).mp compiled]

theorem cost_default (n : Nat) :
    (2*n > 4 ∧ (2*n+1)*2 + 4 ≤ 6*n) ↔ 3 ≤ n := by omega

#print axioms Word.low_unique
#print axioms Word.adjusted
#print axioms Word.first_error
#print axioms Word.sound_complete
#print axioms Word.continuation
#print axioms Word.cost_default
end Word
