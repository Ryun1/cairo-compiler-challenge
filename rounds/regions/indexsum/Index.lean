import Std

namespace Index

abbrev P : Nat := 2^251 + 17*2^192 + 1

-- A successful update must advance the counter before another update
-- can execute. The final addition may precede the first failing tick.
inductive Event where
  | abort (reason : Nat)
  | charge (amount : Nat)

inductive Outcome where
  | ok (total counter : Nat)
  | application (reason counter : Nat)
  | addition (counter : Nat)
  | increment (counter : Nat)
  | projection (counter : Nat)
  deriving DecidableEq

def valid (cap : Nat) : Event → Prop
  | .abort _ => True
  | .charge amount => amount ≤ cap

def source (limit last : Nat) : List Event → Nat → Nat → Outcome
  | [], i, x => .ok x i
  | .abort reason::_, i, _ => .application reason i
  | .charge amount::rest, i, x =>
    if x + amount ≤ limit then
      if i < last then source limit last rest (i+1) (x+amount)
      else .increment i
    else .addition i

def promoted (limit last : Nat) : List Event → Nat → Nat → Outcome
  | [], i, x => if x ≤ limit then .ok x i else .projection i
  | .abort reason::_, i, _ => .application reason i
  | .charge amount::rest, i, x =>
    if i < last then promoted limit last rest (i+1) ((x+amount)%P)
    else .increment i

theorem division_guard (limit last cap : Nat) :
    cap ≤ limit / (last+1) ↔ (last+1)*cap ≤ limit := by
  rw [Nat.le_div_iff_mul_le (by omega), Nat.mul_comm]

theorem step (limit last cap i x amount : Nat)
    (guard : cap ≤ limit / (last+1)) (h : i ≤ last)
    (invariant : x ≤ i*cap) (ok : amount ≤ cap) :
    x+amount ≤ (i+1)*cap ∧ (i+1)*cap ≤ limit := by
  constructor
  · rw [Nat.succ_mul]
    omega
  exact Nat.le_trans (Nat.mul_le_mul_right _ (Nat.succ_le_succ h))
    ((division_guard _ _ _).mp guard)

-- The initial index need not be zero. Any unsigned start admits fewer
-- updates than, or the same number as, a start at zero. A bounded pair
-- can also come from a caller specializing and executing the first step.
theorem simulate (limit last cap : Nat) (small : limit < P)
    (guard : cap ≤ limit / (last+1))
    (events : List Event) (all : ∀ e ∈ events, valid cap e)
    (i x : Nat) (h : i ≤ last) (invariant : x ≤ i*cap) :
    source limit last events i x = promoted limit last events i x := by
  induction events generalizing i x with
  | nil =>
    obtain ⟨hx,hl⟩ := step _ _ _ _ _ 0 guard h invariant (by omega)
    rw [source,promoted,ite_eq_left (by omega)]
  | cons e rest ih =>
    cases e with
    | abort => rfl
    | charge amount =>
      have ok : amount ≤ cap := all (.charge amount) (by simp)
      obtain ⟨bound,within⟩ := step _ _ _ _ _ _ guard h invariant ok
      rw [source,promoted,ite_eq_left (by omega),Nat.mod_eq_of_lt (by omega)]
      by_cases t : i < last
      · rw [ite_eq_left t,ite_eq_left t]
        exact ih (fun e h => all e (by simp [h])) _ _ t bound
      · simp [t]

theorem initial (limit last cap : Nat) (small : limit < P)
    (guard : cap ≤ limit / (last+1))
    (events : List Event) (all : ∀ e ∈ events, valid cap e)
    (i : Nat) (h : i ≤ last) :
    source limit last events i 0 = promoted limit last events i 0 :=
  simulate _ _ _ small guard events all i 0 h (by omega)

theorem continuation {α : Type} (observe : Outcome → α)
    (limit last cap : Nat) (small : limit < P) (guard : cap ≤ limit / (last+1))
    (events : List Event) (all : ∀ e ∈ events, valid cap e)
    (i : Nat) (h : i ≤ last) :
    observe (source limit last events i 0) = observe (promoted limit last events i 0) := by
  rw [initial _ _ _ small guard events all i h]

-- The full product of two u64 words is too large. Prices times
-- u32 counts fit, even at the last possible checked increment.
example : (2^32-1) ≤ (2^64-1)/(2^32) := by decide +kernel
example : (2^64-1)*(2^32-1) ≤ (2^128-1)/(2^32) := by decide +kernel
example : ¬ (2^64-1)*(2^64-1) ≤ (2^128-1)/(2^32) := by decide +kernel

-- Dropping the last pre-increment charge from the bound is unsound.
-- With last=1, cap=4, limit=7, one charge fits but two do not.
example : source 7 1 [.charge 4,.charge 4] 0 0 = .addition 1 ∧
    promoted 7 1 [.charge 4,.charge 4] 0 0 = .increment 1 := by decide +kernel
example : source 7 1 [.charge 1,.abort 18] 0 7 = .addition 0 ∧
    promoted 7 1 [.charge 1,.abort 18] 0 7 = .application 18 1 := by decide +kernel

#print axioms Index.division_guard
#print axioms Index.simulate
#print axioms Index.continuation
end Index
