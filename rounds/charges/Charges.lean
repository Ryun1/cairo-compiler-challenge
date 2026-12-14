-- After signed/Signed.lean. Charge each update for every visit.
namespace Charges
open Signed

structure Edit where
  op : Op
  arg : Int

structure Limit where
  op : Op
  term : Range

def delta (e : Edit) := run e.op 0 e.arg
def exact (e : Edit) (x : Int) := run e.op x e.arg
def field (e : Edit) (x : Int) := run e.op x (e.arg%P)%P

def need (l : Limit) : Range :=
  match l.op with
  | .add => ⟨min 0 l.term.lo, max 0 l.term.hi⟩
  | .sub => ⟨min 0 (-l.term.hi), max 0 (-l.term.lo)⟩

def sum : List Limit → Range
  | [] => ⟨0,0⟩
  | l::ls => ⟨(need l).lo + (sum ls).lo,(need l).hi + (sum ls).hi⟩

def times (n : Nat) (r : Range) : Range := ⟨n*r.lo,n*r.hi⟩
def add (r s : Range) := Range.mk (r.lo+s.lo) (r.hi+s.hi)

-- The checker subtracts each charge from separate lower and upper budgets.
def accept (n : Nat) : List Limit → Int → Int → Prop
  | [], a,b => 0 ≤ a ∧ 0 ≤ b
  | l::ls, a,b => let r := times n (need l)
                  0 ≤ a+r.lo ∧ 0 ≤ b-r.hi ∧ accept n ls (a+r.lo) (b-r.hi)

theorem budget (n : Nat) (ls : List Limit) (a b : Int)
    (h : accept n ls a b) : -a ≤ (times n (sum ls)).lo ∧ (times n (sum ls)).hi ≤ b := by
  induction ls generalizing a b with
  | nil => simp [accept,times,sum] at *; omega
  | cons l ls ih =>
    simp only [accept] at h
    have t := ih _ _ h.2.2
    simp only [times,sum,Int.mul_add] at *
    omega

inductive Visit : List Limit → List Edit → Prop
  | nil : Visit [] []
  | skip {l ls es} : Visit ls es → Visit (l::ls) es
  | step {l : Limit} {ls es v} :
      inside l.term v → Visit ls es → Visit (l::ls) (⟨l.op,v⟩::es)

def bounds : List Edit → Range
  | [] => ⟨0,0⟩
  | e::es => ⟨min 0 (delta e) + (bounds es).lo, max 0 (delta e) + (bounds es).hi⟩

def covers (r s : Range) := r.lo ≤ s.lo ∧ s.hi ≤ r.hi

theorem one {ls es} (h : Visit ls es) : covers (sum ls) (bounds es) := by
  induction h with
  | nil => simp [covers,sum,bounds]
  | @skip l ls es _ ih =>
    cases l with
    | mk op t => cases op <;> simp only [sum,covers,need] at * <;> omega
  | @step l ls es v hv _ ih =>
    cases l with
    | mk op t => cases op <;> simp only [sum,covers,need,inside,bounds,delta,run] at * <;> omega

theorem concat (xs ys : List Edit) :
    bounds (xs ++ ys) = add (bounds xs) (bounds ys) := by
  induction xs with
  | nil => simp [bounds,add]
  | cons e es ih => simp [bounds,ih,add,Int.add_assoc]

-- A short last visit may end in any retained failure. Empty visits
-- can pad a shorter trace to the original counter bound.
theorem many (ls : List Limit) (rows : List (List Edit))
    (h : ∀ row ∈ rows, Visit ls row) :
    covers (times rows.length (sum ls)) (bounds rows.flatten) := by
  induction rows with
  | nil => simp [bounds,times,covers]
  | cons row rest ih =>
    have h1 := one (h row (by simp))
    have h2 := ih (fun x hx => h x (by simp [hx]))
    simp [covers,times,concat,add,Int.add_mul] at *
    omega

def decode (r : Range) (v : Int) := (v-r.lo)%P + r.lo

def original (r : Range) : Int → List Edit → Option Int
  | x, [] => some x
  | x, e::es => if r.lo ≤ exact e x ∧ exact e x ≤ r.hi then
                  original r (exact e x) es else none

def promoted (r : Range) : Int → List Edit → Int
  | x, [] => decode r x
  | x, e::es => promoted r (field e x) es

theorem signs (es : List Edit) : (bounds es).lo ≤ 0 ∧ 0 ≤ (bounds es).hi := by
  induction es <;> simp only [bounds] <;> omega

theorem simulate (r : Range) (x : Int) (es : List Edit)
    (width : r.hi - r.lo < P)
    (lo : r.lo ≤ x + (bounds es).lo) (hi : x + (bounds es).hi ≤ r.hi) :
    original r x es = some (promoted r (x%P) es) := by
  induction es generalizing x with
  | nil =>
    simp only [bounds] at lo hi
    simp only [original,promoted,decode,Int.emod_sub_emod]
    rw [Int.emod_eq_of_lt (by omega) (by omega)]
    simp
  | cons e es ih =>
    have hs := signs es
    have he : exact e x = x + delta e := by
      cases e with
      | mk op v => cases op <;> simp only [exact,delta,run] <;> omega
    simp only [bounds] at lo hi
    have good : r.lo ≤ exact e x ∧ exact e x ≤ r.hi := by omega
    have hf : field e (x%P) = exact e x % P := representation _ _ _
    rw [original,ite_eq_left good,promoted,hf]
    exact ih _ (by omega) (by omega)

theorem fusion (r : Range) (ls : List Limit) (rows : List (List Edit))
    (width : r.hi-r.lo < P) (ok : accept rows.length ls (-r.lo) r.hi)
    (visits : ∀ row ∈ rows, Visit ls row) :
    original r 0 rows.flatten = some (promoted r 0 rows.flatten) := by
  have h := budget _ _ _ _ ok
  have c := many _ _ visits
  unfold covers at c
  simpa using simulate r 0 rows.flatten width (by omega) (by omega)

#print axioms budget
#print axioms one
#print axioms many
#print axioms simulate
#print axioms fusion
end Charges
