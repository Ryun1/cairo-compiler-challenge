-- Runtime u128_safe_divmod, arbitrary field witnesses and both paths.
namespace Checked.Runtime128
open Translation DivMod

abbrev root : Nat := 2^64
def typed (x d : Nat) := x < W ∧ 0 < d ∧ d < W

-- The flag is a field element, not necessarily a Boolean. The hint is
-- not required to choose the only truthful comparison result.
def selected (flag d q : Nat) := if flag = 0 then d else q

structure Trace where
  q : Nat
  r : Nat
  plus : Nat
  gap : Nat
  limit : Nat
  prod : Nat

inductive RC where | quotient | remainder | gap | limit
  deriving DecidableEq

-- Parameterize the four guards to check the necessity of each one.
def checked (skip : Option RC) (i : RC) (n : Nat) : Prop := skip = some i ∨ n < W

def constraints (x d flag : Nat) (s : Trace) (skip : Option RC := none) : Prop :=
  checked skip .quotient s.q ∧ checked skip .remainder s.r ∧
  s.plus = (s.r+1)%prime ∧ d = (s.gap+s.plus)%prime ∧ checked skip .gap s.gap ∧
  s.limit = (selected flag d s.q+(W-root))%prime ∧ checked skip .limit s.limit ∧
  s.prod = (d*s.q)%prime ∧ x = (s.prod+s.r)%prime

def expected (x d flag : Nat) : Trace :=
  ⟨x/d, x%d, x%d+1, d-(x%d+1), selected flag d (x/d)+(W-root), d*(x/d)⟩

-- This is the full set of admissible branch selections.
def admissible (x d flag : Nat) : Prop :=
  (flag = 0 ∧ d < root) ∨ (flag ≠ 0 ∧ x/d < root)

theorem choose (x d flag : Nat) :
    admissible x d flag ↔ selected flag d (x/d) < root := by
  by_cases h : flag = 0 <;> simp [admissible,selected,h]

theorem root_bound (x d : Nat) (h : typed x d) : d < root ∨ x/d < root := by
  obtain ⟨hx,_,_⟩ := h
  have cost := Nat.div_add_mod x d
  by_cases hd : d < root
  · exact .inl hd
  · right
    apply Classical.byContradiction
    intro hq
    have big : root * root ≤ d * (x/d) :=
      Nat.mul_le_mul (Nat.le_of_not_gt hd) (Nat.le_of_not_gt hq)
    have eq : root * root = W := by decide
    omega

theorem carry_bound (d q flag : Nat) (hd : d < W) (hq : q < W)
    (small : selected flag d q < root) : d*q+W < prime := by
  have cap : root*W + W < prime := by decide
  have strong : d*q ≤ root*W := by
    by_cases h : flag = 0
    · simp [selected,h] at small
      exact Nat.mul_le_mul (Nat.le_of_lt small) (Nat.le_of_lt hq)
    · simp [selected,h] at small
      rw [Nat.mul_comm]
      exact Nat.mul_le_mul (Nat.le_of_lt small) (Nat.le_of_lt hd)
  omega

theorem exact_trace (x d flag : Nat) (s : Trace) (h : typed x d) :
    constraints x d flag s ↔ admissible x d flag ∧ s = expected x d flag := by
  have ⟨hx,hd,hw⟩ := h
  have big : 2*W+1 < prime := by decide
  have size : root < W := by decide
  simp only [constraints,checked,reduceCtorEq,false_or,choose]
  constructor
  · rintro ⟨hq,hr,hp,hg,hb,ht,hc,hm,he⟩
    have sel : selected flag d s.q < W := by unfold selected; split <;> assumption
    rw [Nat.mod_eq_of_lt (by omega)] at hp hg ht
    have small : selected flag d s.q < root := by omega
    have bound := carry_bound d s.q flag hw hq small
    rw [Nat.mod_eq_of_lt (by omega)] at hm he
    obtain ⟨q,r⟩ := (Nat.div_mod_unique hd (a := x) (d := s.q) (c := s.r)).mpr (by omega)
    refine ⟨by rw [q]; exact small,?_⟩
    unfold expected
    rw [q,r]
    have gap : d-(s.r+1) = s.gap := by omega
    rw [gap,← hp,← ht,← hm]
  · rintro ⟨small,rfl⟩
    have hr := Nat.mod_lt x hd
    have hq := Nat.div_le_self x d
    have cost := Nat.div_add_mod x d
    dsimp [expected]
    rw [Nat.mod_eq_of_lt (by omega : x%d+1 < prime),
        Nat.mod_eq_of_lt (by omega : (d-(x%d+1))+(x%d+1) < prime),
        Nat.mod_eq_of_lt (by omega : selected flag d (x/d) + (W-root) < prime),
        Nat.mod_eq_of_lt (by omega : d*(x/d) < prime), cost,
        Nat.mod_eq_of_lt (by omega : x < prime)]
    omega

theorem flag_iff (x d flag : Nat) (h : typed x d) :
    (∃ s, constraints x d flag s) ↔ admissible x d flag := by
  simp [exact_trace x d flag _ h]

def suggestedFlag (x d : Nat) : Nat := if x/d < root then 1 else 0

theorem honest (x d : Nat) (h : typed x d) :
    let flag := suggestedFlag x d
    constraints x d flag (expected x d flag) := by
  dsimp only
  rw [exact_trace _ _ _ _ h]
  have := root_bound x d h
  unfold suggestedFlag
  split <;> simp [admissible] <;> omega

#print axioms exact_trace
#print axioms honest
-- None of the four checks is implied by the other three together with
-- the field equations. These malformed witnesses use valid inputs.
def bad (skip : RC) (x d flag : Nat) (s : Trace) : Prop :=
  typed x d ∧ flag < prime ∧
  s.q < prime ∧ s.r < prime ∧ s.plus < prime ∧ s.gap < prime ∧
  s.limit < prime ∧ s.prod < prime ∧ constraints x d flag s (some skip) ∧
  (s.q ≠ x/d ∨ s.r ≠ x%d) ∧ ¬constraints x d flag s

theorem omit_q :
    bad .quotient 1 2 0 ⟨(prime+1)/2,0,1,1,2+(W-root),1⟩ := by
  unfold bad typed constraints checked selected
  decide +kernel

theorem omit_r :
    bad .remainder 0 1 0 ⟨1,prime-1,0,1,1+(W-root),1⟩ := by
  unfold bad typed constraints checked selected
  decide +kernel

theorem omit_gap :
    bad .gap 1 1 1 ⟨0,1,2,prime-1,W-root,0⟩ := by
  unfold bad typed constraints checked selected
  decide +kernel

theorem omit_limit :
    let d := 2^124
    let r := prime%d
    bad .limit 0 d 0 ⟨prime/d,r,r+1,d-(r+1),d+(W-root),d*(prime/d)⟩ := by
  dsimp only
  unfold bad typed constraints checked selected
  decide +kernel

theorem overlap :
    admissible 33 7 0 ∧ admissible 33 7 (prime-1) ∧
    suggestedFlag 33 7 = 1 := by
  unfold admissible suggestedFlag
  decide +kernel

theorem edge :
    admissible root 1 0 ∧ ¬admissible root 1 1 ∧
    ¬admissible (W-1) root 0 ∧ admissible (W-1) root 2 ∧
    admissible (W-1) (W-1) (prime-1) ∧ ¬typed 0 0 := by
  unfold admissible typed
  decide +kernel

-- Even outside the API's NonZero contract, application of the core
-- verification equations to zero has no satisfying witness.
theorem reject_zero (x flag : Nat) (s : Trace) : ¬constraints x 0 flag s := by
  simp only [constraints,checked,reduceCtorEq,false_or]
  rintro ⟨_,hr,hp,hg,hb,_⟩
  have big : 2*W+1 < prime := by decide
  rw [Nat.mod_eq_of_lt (by omega)] at hp hg
  omega

#print axioms omit_limit
#print axioms reject_zero
end Checked.Runtime128
