-- Loaded after the checked addition and two-limb split models.
-- Indexing is by parameter number followed by chronological SSA slots.
namespace Product
open Region

abbrev Row := Bool × Nat × Nat
abbrev Program := List Row
abbrev ceiling := 2^251

def read (xs : List Nat) (i : Nat) := xs[i]?.getD 0

def op (xs : List Nat) (r : Row) :=
  if r.1 then read xs r.2.1 * read xs r.2.2
  else read xs r.2.1 + read xs r.2.2

def within : List Nat → List Nat → Prop
  | [], [] => True
  | x::xs, y::ys => x ≤ y ∧ within xs ys
  | _, _ => False

theorem read_le (i : Nat) (xs ys : List Nat) (h : within xs ys) :
    read xs i ≤ read ys i := by
  induction i generalizing xs ys with
  | zero =>
    cases xs <;> cases ys <;> simp [within] at h <;> simp [read, *]
  | succ i ih =>
    cases xs <;> cases ys <;> simp [within] at h <;> simp [read]
    exact ih _ _ h.2

theorem extend (xs ys : List Nat) (h : within xs ys) (a b : Nat) (hab : a ≤ b) :
    within (xs ++ [a]) (ys ++ [b]) := by
  induction xs generalizing ys with
  | nil =>
    cases ys <;> simp [within] at h <;> simp [within, hab]
  | cons x xs ih =>
    cases ys <;> simp [within] at h
    exact ⟨h.1, ih _ h.2⟩

theorem monotone (xs ys : List Nat) (h : within xs ys) (r : Row) :
    op xs r ≤ op ys r := by
  unfold op
  split
  · exact Nat.mul_le_mul (read_le _ _ _ h) (read_le _ _ _ h)
  · exact Nat.add_le_add (read_le _ _ _ h) (read_le _ _ _ h)

-- Compute an upper bound from actual operand slots for each instruction.
-- A final product of zero never justifies wrapping an earlier node.
def accepts (limits : List Nat) : Program → Bool
  | [] => true
  | r::rs =>
    r.2.1 < limits.length && r.2.2 < limits.length &&
      op limits r < ceiling && accepts (limits ++ [op limits r]) rs

def natural (xs : List Nat) : Program → List Nat
  | [] => []
  | r::rs => let v := op xs r; v :: natural (xs ++ [v]) rs

def source (xs : List Nat) : Program → Option (List Nat)
  | [] => some []
  | r::rs =>
    let v := op xs r
    if v < Word.M then (source (xs ++ [v]) rs).map (v :: ·) else none

def field (xs : List Nat) : Program → List Nat
  | [] => []
  | r::rs => let v := op xs r % P; v :: field (xs ++ [v]) rs

theorem prefixes (xs limits : List Nat) (code : Program)
    (values : within xs limits) (safe : accepts limits code) :
    source xs code = some (natural xs code) ∧
    field xs code = natural xs code ∧ bounded P (natural xs code) := by
  induction code generalizing xs limits with
  | nil => exact ⟨rfl, rfl, trivial⟩
  | cons r rs ih =>
    simp only [accepts, Bool.and_eq_true, decide_eq_true_eq] at safe
    have le := monotone _ _ values r
    have small : op xs r < ceiling := Nat.lt_of_le_of_lt le safe.1.2
    have prime : op xs r < P := Nat.lt_trans small (by decide)
    have word : op xs r < Word.M := Nat.lt_trans small (by decide)
    obtain ⟨a,b,c⟩ := ih _ _ (extend _ _ values _ _ le) safe.2
    simp only [natural, source, field, Nat.mod_eq_of_lt prime, ite_eq_left word, a, b,
               Option.map_some, bounded]
    exact ⟨trivial,trivial,prime,c⟩

-- A consumer can inspect the stream chronologically, including stopping
-- after an arbitrary earlier effect or failing on an unrelated operation.
theorem continuation {α : Type} (observe : List Nat → α) (panic : α)
    (xs limits : List Nat) (code : Program)
    (values : within xs limits) (safe : accepts limits code) :
    (Option.map observe (source xs code)).getD panic = observe (field xs code) := by
  obtain ⟨a,b,_⟩ := prefixes xs limits code values safe
  rw [a,b]
  rfl

theorem last_lt (vs : List Nat) (h : bounded P vs) : result vs < P := by
  induction vs with
  | nil => exact (by decide : 0 < P)
  | cons x xs ih =>
    cases xs with
    | nil => exact h.1
    | cons y ys => exact ih h.2

-- The only split on a materialized output must return precisely the
-- Euclidean limbs, including at the boundary high = 0.
theorem export_exact (xs limits : List Nat) (code : Program)
    (values : within xs limits) (safe : accepts limits code) (hi lo : Nat) :
    Word.LowSplit (result (field xs code)) hi lo ↔
      hi = result (natural xs code) / R ∧ lo = result (natural xs code) % R := by
  obtain ⟨_,h,b⟩ := prefixes xs limits code values safe
  rw [h]
  have prime := last_lt _ b
  constructor
  · exact Word.low_unique _ _ _ prime
  · rintro ⟨rfl,rfl⟩
    exact Word.low_exists _ prime

example : accepts [2^128-1, 2^64-1] [(true,0,1), (false,2,2)] := by decide +kernel
example : accepts [2^128-1, 0] [(true,0,0), (true,2,1)] = false := by decide +kernel
example : accepts [1,1] [(true,0,2)] = false := by decide +kernel

#print axioms Product.prefixes
#print axioms Product.continuation
#print axioms Product.export_exact
end Product
