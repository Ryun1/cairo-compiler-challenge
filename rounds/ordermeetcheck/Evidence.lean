-- Concatenate after Chosen.Result and the order comparison model.
namespace Meet

open Checked.Signed

-- The true child of a TestLessThan event is taken iff the
-- subtraction passes without borrowing. The true child of an
-- equality test is taken iff the subtracted field element is nonzero.
inductive Tree where
  | done (r : Chosen.Result)
  | test (usesHint : Bool) (x y : Int) (yes no : Tree)

namespace Tree

def Valid (lo n : Int) : Tree → Prop
  | .done _ => True
  | .test _ x y t f =>
    (lo ≤ x ∧ x < lo+n) ∧ (lo ≤ y ∧ y < lo+n) ∧ Valid lo n t ∧ Valid lo n f

def eval : Tree → Chosen.Result
  | .done r => r
  | .test true x y t f => if x≥y then eval t else eval f
  | .test false x y t f => if x≠y then eval t else eval f

-- Independent existential choices at every visited hint.
-- Equalities instead branch on the actual encoded difference.
def permits (n : Int) (r : Chosen.Result) : Tree → Prop
  | .done v => r = v
  | .test true x y t f => ∃ h, MixedWord.admitted true n (x-y) h ∧
      (if h≠0 then permits n r t else permits n r f)
  | .test false x y t f => if enc (x-y)≠0 then permits n r t else permits n r f

-- Both directions matter. Every admitted route produces the
-- functional answer and that answer has at least one witness.
theorem accepts_iff (lo n : Int) (r : Chosen.Result) (tree : Tree)
    (width : 0<n ∧ n≤W) (valid : Valid lo n tree) :
    permits n r tree ↔ r = eval tree := by
  induction tree with
  | done v => simp [permits, eval]
  | test hinted x y t f yes no =>
    simp only [Valid] at valid
    obtain ⟨left,right,lt,lf⟩ := valid
    obtain ⟨eq,rule⟩ := Compare.equality x y lo n width left right
    cases hinted
    · simp only [permits, eval, ne_eq, eq, yes lt, no lf]
      split <;> rfl
    · simp only [permits, eval, yes lt, no lf]
      constructor
      · rintro ⟨flag,flagOk,path⟩
        have selected := (rule flag).mp flagOk
        by_cases le : y≤x
        · simpa [selected.mpr le, le, ge_iff_le] using path
        · simpa [mt selected.mp le, le, ge_iff_le] using path
      · intro ok
        refine ⟨if y≤x then 1 else 0, ?_, ?_⟩
        · rw [rule]
          split <;> simp_all
        · split <;> simp_all [ge_iff_le]

#print axioms accepts_iff
end Tree
end Meet
