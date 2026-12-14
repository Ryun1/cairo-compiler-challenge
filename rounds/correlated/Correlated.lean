-- After Normalize. A repeated immutable identifier has the same value
-- every time, even if we use a different endpoint for each coefficient.
namespace Correlated
open Signed Crest Normalize

def lower (lo hi : Env) (t : Nat × Int) :=
  t.2 * (if t.2 < 0 then hi t.1 else lo t.1)

def minimum (lo hi : Env) (ts : List Input) :=
  let (lit,coeffs) := collect ts 0 []
  lit + (coeffs.map (lower lo hi)).sum

theorem below (lo hi e : Env) (box : ∀ i, lo i ≤ e i ∧ e i ≤ hi i)
    (v : Expr) : (v.map (lower lo hi)).sum ≤ dot e v := by
  induction v with
  | nil => simp [dot]
  | cons t v ih =>
    obtain ⟨i,k⟩ := t
    have b := box i
    have h : lower lo hi (i,k) ≤ k * e i := by
      simp only [lower]
      split
      · exact Int.mul_le_mul_of_nonpos_left (by omega) b.2
      · exact Int.mul_le_mul_of_nonneg_left b.1 (by omega)
    simp only [List.map_cons, List.sum_cons, dot]
    omega

theorem bounded (lo hi e : Env) (box : ∀ i, lo i ≤ e i ∧ e i ≤ hi i)
    (ts : List Input) : minimum lo hi ts ≤ (ts.map (weight e)).sum := by
  have a := accumulated e ts 0 []
  have b := below lo hi e box (collect ts 0 []).2
  simp only [dot] at a
  simp only [minimum]
  omega

-- Verify the unit changes in the two scan directions separately.
def bot (lo hi k : Int) := k * (if k < 0 then hi else lo)
theorem inc (l h k : Int) :
    bot l h (k+1) = bot l h k + if k ≥ 0 then l else h := by
  by_cases zero : k = -1
  · subst k
    simp [bot]
    omega
  unfold bot
  split <;> split <;> split <;> first | omega | simp [Int.add_mul]

theorem dec (l h k : Int) :
    bot l h (k-1) = bot l h k - if k > 0 then l else h := by
  have a := inc l h (k-1)
  rw [Int.sub_add_cancel] at a
  split <;> split at a <;> omega

-- Choose the mathematical value as the floor at the current valuation.
-- This lets us reuse the proof that preserves the first fault tag.
def actual (m : Move) : Move := {m with lower := m.value, bounded := Int.le_refl _}

theorem same (op : Op) (r : Range) (x : Int) (s : List Move) :
    eval op r x (s.map actual) = eval op r x s := by
  induction s generalizing x with
  | nil => rfl
  | cons m ms ih =>
    simp only [List.map_cons, eval, actual]
    split <;> simp [ih]

-- Each occurrence carries its own movement and input. Equal values
-- need not come from the same identifier.
structure Entry (e : Env) where
  movement : Move
  input : Input
  rep : weight e input = movement.value

theorem allCuts (lo hi e : Env) (box : ∀ i, lo i ≤ e i ∧ e i ≤ hi i)
    (s : List (Entry e))
    (cuts : ∀ a b, a ++ b = s →
      0 ≤ minimum lo hi (a.map Entry.input) ∧ 0 ≤ minimum lo hi (b.map Entry.input)) :
    certified ((s.map Entry.movement).map actual) := by
  rw [List.map_map]
  intro a b h
  obtain ⟨l,u,eq,ea,eb⟩ := List.map_eq_append_iff.mp h.symm
  have sides := cuts l u eq.symm
  have hp := bounded lo hi e box (l.map Entry.input)
  have hs := bounded lo hi e box (u.map Entry.input)
  rw [← h, ← ea, ← eb]
  simp [floorSum,actual,List.sum_append,Function.comp_def,Entry.rep] at hp hs ⊢
  omega

theorem sharedCheck (lo hi e : Env) (box : ∀ i, lo i ≤ e i ∧ e i ≤ hi i)
    (s : List (Entry e))
    (cuts : ∀ a b, a ++ b = s →
      0 ≤ minimum lo hi (a.map Entry.input) ∧ 0 ≤ minimum lo hi (b.map Entry.input))
    (op : Op) (r : Range) (x : Int) (start : inside r x) (k : Int → Result) :
    bind (eval op r x (s.map Entry.movement)) k =
    bind (tag true (checked r (run op x (grouped e (collect (s.map Entry.input) 0 []))))) k := by
  rw [← same op r x (s.map Entry.movement)]
  apply Normalize.check
  · simp [Function.comp_def,Entry.rep,actual]
  · exact start
  · exact allCuts lo hi e box s cuts

#print axioms inc
#print axioms dec
#print axioms bounded
#print axioms sharedCheck
end Correlated
