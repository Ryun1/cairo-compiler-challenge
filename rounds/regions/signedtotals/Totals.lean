-- Load the signed arithmetic and product lemmas first.
namespace Signed.Totals

def band (o : Op) (term : Range) : Range :=
  match o with
  | .add => ⟨min 0 term.lo, max 0 term.hi⟩
  | .sub => ⟨min 0 (-term.hi), max 0 (-term.lo)⟩

def prefixRange (r : Range) (n : Nat) : Range := ⟨r.lo*n,r.hi*n⟩

theorem nested (o : Op) (term : Range) (i j : Nat) (le : i ≤ j) :
    subset (prefixRange (band o term) i) (prefixRange (band o term) j) := by
  let r := band o term
  have lo : r.lo ≤ 0 := by unfold r; cases o <;> simp [band] <;> omega
  have hi : 0 ≤ r.hi := by unfold r; cases o <;> simp [band] <;> omega
  have nonneg : (0:Int) ≤ i := by omega
  have cmp : (i:Int) ≤ j := by omega
  exact ⟨Int.mul_le_mul_of_nonpos_left lo cmp,
         Int.mul_le_mul_of_nonneg_right (Int.le_trans lo hi) nonneg,
         Int.mul_le_mul_of_nonneg_left cmp hi⟩

theorem extend (o : Op) (term : Range) (i : Nat) (sum amount : Int)
    (atIndex : inside (prefixRange (band o term) i) sum)
    (valid : inside term amount) :
    inside (prefixRange (band o term) (i+1)) (run o sum amount) := by
  unfold inside prefixRange at *
  simp only [Int.natCast_add,Int.cast_ofNat_Int,Int.mul_add,Int.mul_one]
  cases o <;> simp only [band,run] at * <;> omega

-- This guard includes the charge made before a potentially failing tick.
def safe (o : Op) (term target : Range) (last : Nat) :=
  subset (prefixRange (band o term) (last+1)) target

theorem fits (o : Op) (term target : Range) (last i : Nat) (sum : Int)
    (cert : safe o term target last) (le : i ≤ last+1)
    (h : inside (prefixRange (band o term) i) sum) : inside target sum := by
  have hn := nested o term i (last+1) le
  unfold safe at cert
  simp only [inside,subset] at *
  omega

-- The signed projection is modeled by shifting to [0,2*radius).
-- Both a negative and a positive representative round-trip exactly.
def project (radius value : Int) : Int := (value+radius)%P-radius

def width (radius : Int) : Range := ⟨-radius,radius-1⟩

theorem projection (radius value : Int) (small : 2*radius < P)
    (valid : inside (width radius) value) :
    project radius (value%P) = value := by
  simp only [inside,width] at valid
  unfold project
  rw [Int.emod_add_emod, Int.emod_eq_of_lt (by omega) (by omega)]
  omega

inductive Event where
  | abort (reason : Nat)
  | update (amount : Int)

def allowed (term : Range) : Event → Prop
  | .abort _ => True
  | .update amount => inside term amount

inductive Result where
  | done (index : Nat) (value : Int)
  | stopped (index reason : Nat)
  | arithmetic (index : Nat)
  | tick (index : Nat)

variable (o : Op) (radius : Int) (last : Nat)

def original : List Event → Nat → Int → Result
  | [], i, x => .done i x
  | .abort reason::_, i, _ => .stopped i reason
  | .update amount::rest, i, x =>
    let y := run o x amount
    if -radius ≤ y ∧ y < radius then
      if i < last then original rest (i+1) y else .tick i
    else .arithmetic i

def promoted : List Event → Nat → Int → Result
  | [], i, x => .done i (project radius x)
  | .abort reason::_, i, _ => .stopped i reason
  | .update amount::rest, i, x =>
    if i < last then promoted rest (i+1) (run o x (amount%P)%P) else .tick i

theorem simulate (small : 2*radius < P)
    (term : Range) (cert : safe o term (width radius) last)
    (events : List Event) (all : ∀ e ∈ events, allowed term e)
    (i : Nat) (x : Int) (index : i ≤ last)
    (invariant : inside (prefixRange (band o term) i) x) :
    original o radius last events i x = promoted o radius last events i (x%P) := by
  induction events generalizing i x with
  | nil =>
    have ok := fits _ _ _ _ _ _ cert (by omega) invariant
    rw [original,promoted,projection _ _ small ok]
  | cons e rest ih =>
    cases e with
    | abort => rfl
    | update amount =>
      have valid : inside term amount := all (.update amount) (by simp)
      have next := extend o term i x amount invariant valid
      have ok := fits _ _ _ _ _ _ cert (by omega) next
      simp only [inside,width] at ok
      have inRange : -radius ≤ run o x amount ∧ run o x amount < radius := by omega
      simp only [original,promoted,representation,ite_eq_left inRange]
      by_cases h : i < last
      · rw [ite_eq_left h,ite_eq_left h]
        exact ih (fun e he => all e (by simp [he])) _ _ h next
      · rw [ite_eq_right h,ite_eq_right h]

theorem initial (small : 2*radius < P)
    (term : Range) (cert : safe o term (width radius) last)
    (events : List Event) (all : ∀ e ∈ events, allowed term e)
    (i : Nat) (index : i ≤ last) :
    original o radius last events i 0 = promoted o radius last events i 0 := by
  have h := nested o term 0 i (Nat.zero_le _)
  simp [subset,prefixRange] at h
  simpa using simulate o radius last small term cert events all i 0 index h

-- Negating i32::MIN at every step exceeds the i64 limit by one,
-- including the charge before the last tick.
example : ¬ safe .sub (width (2^31)) (width (2^63)) (2^32-1) := by
  simp only [safe,subset,prefixRange,band,width]
  decide +kernel

#print axioms Signed.Totals.initial
#print axioms Signed.Totals.projection
end Signed.Totals
