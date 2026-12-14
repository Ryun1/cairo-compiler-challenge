/- Arithmetic and control-flow rule for a common failure continuation.
   Intervals are inclusive and x is the mathematical integer, before
   any narrowing conversion. No cast truncates, masks or saturates. -/
namespace Chain

structure Interval where
  low : Int
  high : Int
  deriving DecidableEq, Repr

def holds (r : Interval) (x : Int) := r.low ≤ x ∧ x ≤ r.high
instance (r : Interval) (x : Int) : Decidable (holds r x) := by unfold holds; infer_instance

def inside (a b : Interval) := b.low ≤ a.low ∧ a.high ≤ b.high
def chain (v : Interval) : List Interval → Prop
  | [] => True
  | w::ws => inside v w ∧ chain w ws

theorem trans (a b c : Interval) (ab : inside a b) (bc : inside b c) : inside a c := by
  unfold inside at *
  omega

theorem widen (a b : Interval) (x : Int) (ok : holds a x) (ab : inside a b) : holds b x := by
  unfold holds inside at *
  omega

/- The prior chain is in reverse order, last intermediate first. -/
theorem contained (final : Interval) (prior : List Interval) (nested : chain final prior) :
    ∀ r ∈ prior, inside final r := by
  induction prior generalizing final with
  | nil => simp
  | cons w rest ih =>
    rw [chain] at nested
    simp only [List.forall_mem_cons]
    exact ⟨nested.left, fun r seen => trans final w r nested.left (ih w nested.right r seen)⟩

def validate (x : Int) : List Interval → Option (List (Interval × Int))
  | [] => some []
  | r::rs => if holds r x then (validate x rs).map ((r,x) :: ·) else none

def restored (x : Int) (prior : List Interval) := prior.map fun r => (r,x)

theorem succeeds (rs : List Interval) (x : Int) (fits : ∀ r ∈ rs, holds r x) :
    validate x rs = some (restored x rs) := by
  induction rs with
  | nil => rfl
  | cons r rs ih =>
    simp only [List.forall_mem_cons] at fits
    rw [validate, ite_eq_left fits.left, ih fits.right]
    rfl

theorem fails (rs : List Interval) (x : Int) (bad : Interval)
    (atStep : bad ∈ rs) (invalid : ¬holds bad x) : validate x rs = none := by
  induction rs with
  | nil => simp at atStep
  | cons r rs ih =>
    rw [validate]
    split
    · have ne : bad ≠ r := by intro eq; subst r; contradiction
      have tail : bad ∈ rs := by simpa [ne] using atStep
      simp [ih tail]
    · rfl

def direct (x : Int) (prior : List Interval) (final : Interval) :=
  if holds final x then some (restored x (prior.reverse ++ [final])) else none

theorem equivalent (x : Int) (prior : List Interval) (final : Interval)
    (nested : chain final prior) :
    validate x (prior.reverse ++ [final]) = direct x prior final := by
  unfold direct
  split
  next ok =>
    apply succeeds
    intro r member
    simp at member
    rcases member with seen | eq
    · exact widen _ _ x ok (contained final prior nested r seen)
    · exact eq ▸ ok
  next no => exact fails _ x final (by simp) no

theorem continuation {α : Type} (x : Int) (prior : List Interval) (final : Interval)
    (nested : chain final prior) (miss : α) (useValues : List (Interval × Int) → α) :
    (validate x (prior.reverse ++ [final])).elim miss useValues =
      (direct x prior final).elim miss useValues := by
  rw [equivalent x prior final nested]

theorem witnesses (x : Int) (prior : List Interval) (final : Interval)
    (nested : chain final prior) (ok : holds final x) :
    ∀ p ∈ restored x prior, holds p.1 p.2 ∧ p.2 = x := by
  intro p proof
  obtain ⟨r,seen,rfl⟩ := List.mem_map.mp proof
  exact ⟨widen _ _ _ ok (contained final prior nested r seen),rfl⟩

def R : Int := 2^128
def P : Int := 2^251 + 17*2^192 + 1

/- Direct integer success uses two checks on x-lo and x+(R-hi-1),
   or one when a typed lower bound already holds. -/
theorem check (x : Int) (small : -R ≤ x ∧ x < 2*R) :
    x%P < R ↔ 0 ≤ x ∧ x < R := by
  by_cases n : x < 0
  · rw [← Int.add_mul_emod_self_right _ 1 P,Int.one_mul,Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> unfold R at * <;> omega
  · rw [Int.emod_eq_of_lt]
    all_goals (try unfold P at *) <;> unfold R at * <;> omega

theorem hit (x lo hi : Int)
    (near : -R ≤ x-lo ∧ x < lo+2*R ∧ -R ≤ x+R-hi-1 ∧ x+R-hi-1 < 2*R)
    (narrow : hi-lo < R) :
    (x-lo)%P < R ∧ (x+R-hi-1)%P < R ↔ holds ⟨lo,hi⟩ x := by
  rw [check _ (by omega),check _ (by omega)]
  simp only [holds]
  omega

theorem unsignedMiss (x hi : Int) (fits : 0 ≤ x ∧ x < R ∧ 0 ≤ hi ∧ hi < R) :
    (x-(hi+1))%P < R ↔ hi < x := by
  rw [check _ (by omega)]
  omega

theorem unsignedHit (x hi : Int) (fits : 0 ≤ x ∧ x < R ∧ 0 ≤ hi ∧ hi < R) :
    (x+R-hi-1)%P < R ↔ x ≤ hi := by
  rw [check _ (by omega)]
  omega

theorem fieldBound : 2^64 < P%(R-1) := by decide +kernel

theorem signedField : holds ⟨-128,127⟩ ((P-1)-P) ∧ ¬holds ⟨0,127⟩ (P-1) := by
  simp only [holds,P]
  omega

theorem outside : validate (-1) [⟨0,65535⟩,⟨-128,127⟩] = none ∧
    (direct (-1) [⟨0,65535⟩] ⟨-128,127⟩).isSome := by decide

#print axioms trans
#print axioms widen
#print axioms contained
#print axioms succeeds
#print axioms fails
#print axioms equivalent
#print axioms continuation
#print axioms witnesses
#print axioms check
#print axioms hit
#print axioms unsignedMiss
#print axioms unsignedHit
#print axioms fieldBound
#print axioms signedField
#print axioms outside
end Chain
