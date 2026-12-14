-- Load after Region, Wide, Guards and Word. The model is agnostic to
-- whether either limb is returned, discarded, or used for a later test.
namespace Limbs
open Region

structure Product where
  x : Nat
  y : Nat
  upper : Nat
  other : Nat
  left : x ≤ upper
  right : y ≤ other
  cap : upper * other < 2^251

def value (p : Product) := p.x * p.y

theorem safe (p : Product) : value p < P := by
  exact Nat.lt_trans (Nat.lt_of_le_of_lt (Nat.mul_le_mul p.left p.right) p.cap)
      (by decide : 2^251 < P)

-- Arbitrary branch selection and arbitrary hinted limbs, subject to the
-- actual split constraints. The narrow path constructs a zero high limb.
def split (p : Product) (hi lo : Nat) : Prop :=
  Word.LowSplit (value p % P) hi lo

theorem exact (p : Product) (hi lo : Nat) :
    split p hi lo ↔ hi = value p / R ∧ lo = value p % R := by
  unfold split
  rw [Nat.mod_eq_of_lt (safe p)]
  constructor
  · exact Word.low_unique _ _ _ (safe p)
  · rintro ⟨rfl, rfl⟩
    exact Word.low_exists _ (safe p)

theorem limbs (p : Product) (hi lo : Nat) (w : split p hi lo) :
    hi < R ∧ lo < R ∧ value p = hi * R + lo := by
  have ⟨a,b⟩ := (exact p hi lo).mp w
  have lt := safe p
  simp only [P,R,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd] at *
  omega

def checked (v : Nat) := if v < R then some v else none

theorem overflow (p : Product) (hi lo : Nat) (w : split p hi lo) :
    (if hi = 0 then some lo else none) = checked (value p) := by
  obtain ⟨_,small,e⟩ := limbs p hi lo w
  unfold checked
  simp only [R,Nat.reducePow] at *
  split <;> split <;> first | rfl | (congr; omega) | omega

-- Includes arbitrary state, emitted events and early exits represented
-- in the observation type. A caller can consume both limbs many times.
theorem continuation {α : Type} (p : Product) (observe : Nat → Nat → α) (out : α) :
    (∃ hi lo, split p hi lo ∧ observe hi lo = out)
      ↔ observe (value p / R) (value p % R) = out := by
  simp [exact, and_assoc]

-- Contextual refinement for a list of dynamically chosen products.
-- The caller record, including output, panic state and accumulated
-- effects, is passed unchanged to the next original computation.
structure Step (α : Type) where
  inputs : α → Product
  consume : α → Nat → Nat → α

variable {α : Type}

def source : List (Step α) → α → α
  | [], s => s
  | a::as, s =>
    let v := value (a.inputs s)
    source as (a.consume s (v / R) (v % R))

def run : List (Step α) → α → α → Prop
  | [], s, t => s = t
  | a::as, s, t =>
    ∃ hi lo, split (a.inputs s) hi lo ∧ run as (a.consume s hi lo) t

theorem sequence (xs : List (Step α)) (s t : α) :
    run xs s t ↔ source xs s = t := by
  induction xs generalizing s with
  | nil => rfl
  | cons a as ih =>
    simp only [run,source,ih]
    exact continuation (a.inputs s) (fun hi lo => source as (a.consume s hi lo)) t

#print axioms Limbs.exact
#print axioms Limbs.limbs
#print axioms Limbs.overflow
#print axioms Limbs.sequence
end Limbs
