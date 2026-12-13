-- Load after Signed.lean and signedtotals/Totals.lean.
namespace Collective
open Signed Signed.Totals

structure Slot where
  op : Op
  term : Range
  output : Range

-- An arbitrary number of independent selected slots. The ordinary state
-- σ includes every retained accumulator and the trace of all observable
-- operations, including those before an early exit or panic.
variable {I σ : Type}
variable (slots : I → Slot) (last : Nat)

def certificate :=
  ∀ j, safe (slots j).op (slots j).term (slots j).output last ∧
    (slots j).output.hi - (slots j).output.lo < P

def invariant (i : Nat) (v : I → Int) :=
  ∀ j, inside (prefixRange (band (slots j).op (slots j).term) i) (v j)

def ready (t : I → Int) := ∀ j, inside (slots j).term (t j)
def within (v : I → Int) := ∀ j, inside (slots j).output (v j)
def step (v t : I → Int) := fun j => run (slots j).op (v j) (t j)
def encode (v : I → Int) := fun j => (v j)%P
def decode (w : I → Int) := fun j =>
  (w j - (slots j).output.lo)%P + (slots j).output.lo

theorem step_encodes (v t : I → Int) :
    encode (step slots (encode v) (encode t)) = encode (step slots v t) := by
  funext j
  exact representation _ _ _

theorem step_safe (i : Nat) (v t : I → Int)
    (h : invariant slots i v) (ok : ready slots t) :
    invariant slots (i+1) (step slots v t) := by
  intro j
  exact extend _ _ _ _ _ (h j) (ok j)

theorem projects (cert : certificate slots last)
    (i : Nat) (v : I → Int) (le : i ≤ last+1)
    (h : invariant slots i v) :
    within slots v ∧ decode slots (encode v) = v := by
  have fit : within slots v := fun j => fits _ _ _ _ _ _ (cert j).1 le (h j)
  refine ⟨fit,?_⟩
  funext j
  have span := (cert j).2
  obtain ⟨lo,hi⟩ := fit j
  simp only [decode,encode]
  rw [Int.emod_sub_emod, Int.emod_eq_of_lt (by omega) (by omega)]
  omega

-- Each iteration's observable computation can halt at any point,
-- including between selected updates or inside a retained checked
-- operation. If it reaches the back edge, all selected contributions
-- are available and independent of the selected accumulator values.
inductive Frame (I σ : Type) where
  | halt (state : σ)
  | charges (state : σ) (terms : I → Int)

inductive Result (I σ : Type) where
  | done (i : Nat) (state : σ) (values : I → Int)
  | stopped (i : Nat) (state : σ)
  | tick (i : Nat) (state : σ)
  | bad (i : Nat)

variable (body : Nat → σ → Frame I σ)
open scoped Classical

noncomputable def original : Nat → Nat → σ → (I → Int) → Result I σ
  | 0, i, s, v => .done i s v
  | n+1, i, s, v =>
    match body i s with
    | .halt trace => .stopped i trace
    | .charges trace terms =>
      let totals := step slots v terms
      if within slots totals then
        if i < last then original n (i+1) trace totals else .tick i trace
      else .bad i

def promoted : Nat → Nat → σ → (I → Int) → Result I σ
  | 0, i, s, v => .done i s (decode slots v)
  | n+1, i, s, v =>
    match body i s with
    | .halt trace => .stopped i trace
    | .charges trace terms =>
      if i < last then promoted n (i+1) trace (encode (step slots v (encode terms)))
      else .tick i trace

theorem preserve (cert : certificate slots last)
    (valid : ∀ i s trace terms, body i s = .charges trace terms → ready slots terms)
    (fuel i : Nat) (s : σ) (v : I → Int) (le : i ≤ last)
    (h : invariant slots i v) :
    original slots last body fuel i s v =
    promoted slots last body fuel i s (encode v) := by
  induction fuel generalizing i s v with
  | zero => rw [original,promoted,(projects _ _ cert i v (by omega) h).2]
  | succ n ih =>
    rw [original,promoted]
    cases evt : body i s with
    | halt trace => rfl
    | charges trace terms =>
      have next := step_safe _ _ _ _ h (valid _ _ _ _ evt)
      have ok := (projects _ _ cert _ _ (by omega) next).1
      simp only [ite_eq_left ok,step_encodes]
      by_cases t : i < last
      · rw [ite_eq_left t,ite_eq_left t]
        exact ih _ _ _ t next
      · rw [ite_eq_right t,ite_eq_right t]

theorem initial (cert : certificate slots last)
    (valid : ∀ i s trace terms, body i s = .charges trace terms → ready slots terms)
    (fuel i : Nat) (s : σ) (le : i ≤ last) :
    original slots last body fuel i s (fun _ => 0) =
    promoted slots last body fuel i s (fun _ => 0) := by
  have start : invariant slots i (fun _ => 0) := by
    intro j
    have h := nested (slots j).op (slots j).term 0 i (Nat.zero_le _)
    simp [subset,prefixRange] at h
    exact h
  have zero : encode (fun _ : I => 0) = (fun _ => 0) := by funext j; simp [encode]
  rw [preserve _ _ _ cert valid fuel i s _ le start,zero]

#print axioms Collective.initial
#print axioms Collective.projects
end Collective
