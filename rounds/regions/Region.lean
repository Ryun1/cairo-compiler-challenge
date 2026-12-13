import Std

-- Arithmetic semantics of the region recognizer. The SSA graph, uses and
-- input values are arbitrary. Existing independent total instructions have
-- already supplied their values as leaves. All failures have the same
-- continuation. No arithmetic node has an observable effect on its own.
namespace Region
abbrev R := 2^128
abbrev P := 2^251 + 17 * 2^192 + 1

inductive Arg where
  | input : Nat → Arg
  | prior : Nat → Arg

def Arg.eval (values : Nat → Nat) : Arg → Nat
  | .input x => x
  | .prior i => values i

def Arg.width (widths : Nat → Nat) (m : Nat) : Arg → Nat
  | .input _ => m
  | .prior i => widths i

def Arg.safe (m j : Nat) : Arg → Prop
  | .input x => x ≤ m
  | .prior i => i < j

def Arg.slots (i : Nat) : Arg → Nat
  | .input _ => 0
  | .prior k => if i=k then 1 else 0

def total (f : Nat → Nat) : Nat → Nat
  | 0 => 0
  | n+1 => total f n + f n

theorem total_le (f g : Nat → Nat) (n : Nat)
    (h : ∀ i < n, f i ≤ g i) : total f n ≤ total g n := by
  induction n with
  | zero => exact Nat.le_refl 0
  | succ n ih =>
    exact Nat.add_le_add (ih (fun i hi => h i (by omega))) (h n (by omega))

theorem equal_totals (f g : Nat → Nat) (n : Nat)
    (h : ∀ i < n, f i ≤ g i) (complete : total f n = total g n) :
    ∀ i < n, f i = g i := by
  induction n with
  | zero => omega
  | succ n ih =>
    have h' : ∀ i < n, f i ≤ g i := fun i hi => h i (by omega)
    have := total_le f g n h'
    have := h n (by omega)
    simp only [total] at complete
    intro i hi
    by_cases hi' : i < n
    · exact ih h' (by omega) i hi'
    · have eq : i = n := by omega
      rw [eq]
      omega

theorem occurrence (f : Nat → Nat) (n : Nat) (h : 0 < total f n) :
    ∃ i < n, 0 < f i := by
  induction n with
  | zero => simp [total] at h
  | succ n ih =>
    simp only [total] at h
    by_cases a : 0 < f n
    · exact ⟨n, by omega, a⟩
    · obtain ⟨i,hi,used⟩ := ih (by omega)
      exact ⟨i,by omega,used⟩

structure Graph where
  root : Nat
  limit : Nat
  left : Nat → Arg
  right : Nat → Arg
  val : Nat → Nat
  span : Nat → Nat
  uses : Nat → Nat

-- Count both operand slots, including x + x.
def consumed (g : Graph) (i : Nat) :=
  total (fun j => Arg.slots i (g.left j) + Arg.slots i (g.right j)) (g.root+1)

structure Valid (g : Graph) : Prop where
  lt : g.limit < R
  lhs : ∀ j ≤ g.root, Arg.safe g.limit j (g.left j)
  rhs : ∀ j ≤ g.root, Arg.safe g.limit j (g.right j)
  semantics : ∀ j ≤ g.root,
      g.val j = Arg.eval g.val (g.left j) + Arg.eval g.val (g.right j)
  width : ∀ j ≤ g.root,
      g.span j = Arg.width g.span g.limit (g.left j) + Arg.width g.span g.limit (g.right j)
  representable : ∀ j ≤ g.root, g.span j < R
  -- Any use inside the region counts towards the SSA total.
  accounted : ∀ i < g.root, consumed g i ≤ g.uses i
  live : ∀ i < g.root, 0 < g.uses i
  -- No outstanding use of any earlier result at the chosen boundary.
  closed : total (consumed g) g.root = total g.uses g.root

theorem feeds (g : Graph) (ok : Valid g) (i : Nat) (hi : i < g.root) :
    ∃ j, i < j ∧ j ≤ g.root ∧ g.val i ≤ g.val j := by
  have h : 0 < consumed g i := by
    rw [equal_totals _ _ _ ok.accounted ok.closed i hi]
    exact ok.live i hi
  obtain ⟨j,hj,hits⟩ := occurrence _ _ h
  have bound : j ≤ g.root := by omega
  have aux (a : Arg) (hs : Arg.safe g.limit j a) (ha : 0 < Arg.slots i a) :
      i < j ∧ g.val i = Arg.eval g.val a := by
    cases a with
    | input => simp [Arg.slots] at ha
    | prior k =>
      by_cases eq : i=k
      · subst k
        exact ⟨hs, rfl⟩
      · simp [Arg.slots,eq] at ha
  have eq := ok.semantics j bound
  by_cases hl : 0 < Arg.slots i (g.left j)
  · have p := aux _ (ok.lhs j bound) hl
    exact ⟨j,p.1,bound,by omega⟩
  · have p := aux _ (ok.rhs j bound) (by omega)
    exact ⟨j,p.1,bound,by omega⟩

theorem dominates (g : Graph) (ok : Valid g) (n : Nat) :
    ∀ i ≤ g.root, g.root-i ≤ n → g.val i ≤ g.val g.root := by
  induction n with
  | zero =>
    intro i hi gap
    have : i = g.root := by omega
    simp [this]
  | succ n ih =>
    intro i hi gap
    by_cases he : i = g.root
    · simp [he]
    · obtain ⟨j,hij,hj,bound⟩ := feeds g ok i (by omega)
      exact Nat.le_trans bound (ih j hj (by omega))

theorem within_span (g : Graph) (ok : Valid g) (i : Nat) (hi : i ≤ g.root) :
    g.val i ≤ g.span i := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    have arg (a : Arg) (hs : Arg.safe g.limit i a) :
        Arg.eval g.val a ≤ Arg.width g.span g.limit a := by
      cases a with
      | input => exact hs
      | prior k =>
        have hk : k < i := hs
        exact ih k hk (by omega)
    rw [ok.semantics i hi, ok.width i hi]
    exact Nat.add_le_add (arg _ (ok.lhs i hi)) (arg _ (ok.rhs i hi))

-- Execute every original check in order. On failure later checks are
-- skipped; the caller sees the same failure continuation in all cases.
def checked (g : Graph) : Nat → Option Nat
  | 0 => if g.val 0 ≤ g.limit then some (g.val 0) else none
  | k+1 => match checked g k with
    | none => none
    | some _ => if g.val (k+1) ≤ g.limit then some (g.val (k+1)) else none

theorem accepted (g : Graph) (n : Nat) (h : ∀ i ≤ n, g.val i ≤ g.limit) :
    checked g n = some (g.val n) := by
  induction n with
  | zero => simp [checked,h 0 (by omega)]
  | succ n ih =>
    rw [checked,ih (fun i hi => h i (by omega))]
    simp [h (n+1) (by omega)]

theorem fuse (g : Graph) (ok : Valid g) :
    checked g g.root = if g.val g.root ≤ g.limit then some (g.val g.root) else none := by
  split
  · next h =>
    exact accepted g g.root (fun i hi =>
      Nat.le_trans (dominates g ok g.root i hi (by omega)) h)
  · next h =>
    generalize g.root = n at *
    cases n with
    | zero => simp [checked,h]
    | succ n =>
      rw [checked]
      cases checked g n <;> simp [h]

-- The emitted directional downcast verifies a single range-check witness.
-- Wrong hints cannot change the branch. Field reduction is explicit.
def upper (y bound : Nat) (out : Option Nat) : Prop :=
  ∃ r, r < R ∧ match out with
    | some v => v = y ∧ r = (y+(R-bound))%P
    | none => y = (r+bound)%P

theorem sound_complete (g : Graph) (ok : Valid g) (out : Option Nat) :
    upper (g.val g.root % P) (g.limit+1) out ↔ out = checked g g.root := by
  have hp : R + R < P := by decide
  have hl := ok.lt
  have hy : g.val g.root < R := Nat.lt_of_le_of_lt
    (within_span g ok g.root (Nat.le_refl _)) (ok.representable _ (Nat.le_refl _))
  rw [fuse g ok,Nat.mod_eq_of_lt (by omega)]
  cases out with
  | some v =>
    simp [upper, Nat.mod_eq_of_lt (show g.val g.root+(R-(g.limit+1))<P by omega)]
    omega
  | none =>
    simp only [upper]
    constructor
    · rintro ⟨r,hr,eq⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      rw [ite_eq_right (by omega)]
    · intro e
      have : g.limit < g.val g.root := by
        split at e
        · contradiction
        · omega
      exact ⟨g.val g.root-(g.limit+1),by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega⟩

#print axioms Region.sound_complete
end Region
