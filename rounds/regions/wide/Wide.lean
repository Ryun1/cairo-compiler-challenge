-- Load after ../Region.lean. g.span is the number of leaves in the
-- fully expanded expression, counting every use of every shared term.
namespace Wide
open Region
abbrev H := 10633823966279327296825105735305134080

structure Closed (g : Graph) : Prop where
  limit : g.limit = R - 1
  lhs : ∀ j ≤ g.root, Arg.safe g.limit j (g.left j)
  rhs : ∀ j ≤ g.root, Arg.safe g.limit j (g.right j)
  semantics : ∀ j ≤ g.root,
      g.val j = Arg.eval g.val (g.left j) + Arg.eval g.val (g.right j)
  accounted : ∀ i < g.root, consumed g i ≤ g.uses i
  live : ∀ i < g.root, 0 < g.uses i
  closed : total (consumed g) g.root = total g.uses g.root

structure Capped (g : Graph) : Prop extends Closed g where
  weight : ∀ j ≤ g.root,
      g.span j = Arg.width g.span 1 (g.left j) + Arg.width g.span 1 (g.right j)
  cap : ∀ j ≤ g.root, g.span j ≤ 2^122

theorem no_wrap (g : Graph) (ok : Capped g) (i : Nat) (hi : i ≤ g.root) :
    g.val i ≤ g.span i * (R-1) ∧ g.val i < P := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    have arg (a : Arg) (hs : Arg.safe g.limit i a) :
        Arg.eval g.val a ≤ Arg.width g.span 1 a * (R-1) := by
      cases a with
      | input =>
        simp only [Arg.width, Nat.one_mul, Arg.eval]
        rw [← ok.limit]
        exact hs
      | prior k =>
        have hk : k < i := hs
        exact (ih k hk (by omega)).1
    have bound : g.val i ≤ g.span i * (R-1) := by
      rw [ok.semantics i hi, ok.weight i hi, Nat.add_mul]
      exact Nat.add_le_add (arg _ (ok.lhs i hi)) (arg _ (ok.rhs i hi))
    have m := Nat.mul_le_mul_right (R-1) (ok.cap i hi)
    exact ⟨bound, Nat.lt_of_le_of_lt (Nat.le_trans bound m) (by decide)⟩

-- Each emitted addition reduces modulo the field, including additions
-- on paths where the original would have stopped at an earlier node.
def FieldRun (g : Graph) (actual : Nat → Nat) : Prop :=
  ∀ j ≤ g.root, actual j = (Arg.eval actual (g.left j) + Arg.eval actual (g.right j)) % P

theorem exact_field (g : Graph) (ok : Capped g) (v : Nat → Nat) (run : FieldRun g v)
    (i : Nat) (hi : i ≤ g.root) : v i = g.val i := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    have arg (a : Arg) (hs : Arg.safe g.limit i a) :
        Arg.eval v a = Arg.eval g.val a := by
      cases a with
      | input => rfl
      | prior k =>
        have hk : k < i := hs
        exact ih k hk (by omega)
    rw [run i hi, arg _ (ok.lhs i hi), arg _ (ok.rhs i hi), ← ok.semantics i hi,
        Nat.mod_eq_of_lt (no_wrap g ok i hi).2]

-- Closure implies each non-root occurs in a later sum. Thus no earlier
-- failure can disappear, including failures in parallel branches.
theorem dominates (g : Graph) (ok : Closed g) (n : Nat) :
    ∀ i ≤ g.root, g.root-i ≤ n → g.val i ≤ g.val g.root := by
  induction n with
  | zero =>
    intro i hi gap
    have : i = g.root := by omega
    simp [this]
  | succ n ih =>
    intro i hi gap
    by_cases eq : i = g.root
    · simp [eq]
    have live : 0 < consumed g i := by
      rw [equal_totals _ _ _ ok.accounted ok.closed i (by omega)]
      exact ok.live i (by omega)
    obtain ⟨j,hj,hits⟩ := occurrence _ _ live
    have bound : j ≤ g.root := by omega
    have edge (a : Arg) (hs : Arg.safe g.limit j a) (ha : 0 < Arg.slots i a) :
        i < j ∧ g.val i = Arg.eval g.val a := by
      cases a with
      | input => simp [Arg.slots] at ha
      | prior k =>
        by_cases e : i=k
        · subst k
          exact ⟨hs, rfl⟩
        · simp [Arg.slots,e] at ha
    have add := ok.semantics j bound
    by_cases hl : 0 < Arg.slots i (g.left j)
    · have e := edge _ (ok.lhs j bound) hl
      exact Nat.le_trans (show g.val i ≤ g.val j by omega) (ih j bound (by omega))
    · have e := edge _ (ok.rhs j bound) (by omega)
      exact Nat.le_trans (show g.val i ≤ g.val j by omega) (ih j bound (by omega))

theorem stop (g : Graph) (ok : Closed g) :
    checked g g.root = if g.val g.root < R then some (g.val g.root) else none := by
  have h := ok.limit
  have r : 0 < R := by decide
  split
  · next good =>
    exact accepted g g.root (fun i hi =>
      Nat.le_trans (dominates g ok g.root i hi (by omega)) (by omega))
  · next bad =>
    generalize g.root = n at *
    cases n with
    | zero => simp only [checked]; rw [ite_eq_right (by omega)]
    | succ n =>
      rw [checked]
      cases checked g n <;> simp only <;> first | rfl | rw [ite_eq_right (by omega)]

theorem earlier_failure (g : Graph) (ok : Closed g) (i : Nat)
    (hi : i ≤ g.root) (fails : R ≤ g.val i) :
    checked g g.root = none ∧ R ≤ g.val g.root := by
  have h := Nat.le_trans fails (dominates g ok g.root i hi (by omega))
  rw [stop g ok, ite_eq_right (Nat.not_lt.mpr h)]
  exact ⟨rfl,h⟩

-- Exact branch obligations in build_u128_from_felt252. A hint may
-- supply any quotient and remainder. Its result must satisfy three
-- range checks, recomposition in the field and a nonzero quotient.
def Split (y : Nat) : Option Nat → Prop
  | some z => z = y ∧ y < R
  | none => ∃ a b, a < R ∧ b < R ∧ y = (a*R+b)%P ∧
      (if a = H then (b+(R-1))%P else (a+(R-H))%P) < R ∧ a ≠ 0

theorem split_spec (y : Nat) (hy : y < P) (out : Option Nat) :
    Split y out ↔ out = if y < R then some y else none := by
  have prime : P = H*R+1 := by decide
  have hp : R+R < P := by decide
  have hh : H < R := by decide
  cases out with
  | some v =>
    simp only [Split]
    split <;> simp_all
  | none =>
    simp only [Split]
    constructor
    · rintro ⟨a,b,ha,hb,repr,rc,nonzero⟩
      rw [Nat.mod_eq_of_lt (show b+(R-1)<P by omega),
          Nat.mod_eq_of_lt (show a+(R-H)<P by omega)] at rc
      have exactLimb : a*R+b < P := by
        split at rc <;> simp only [R, H, P, Nat.reducePow, Nat.reduceMul, Nat.reduceAdd, Nat.reduceSub] at * <;> omega
      rw [Nat.mod_eq_of_lt exactLimb] at repr
      rw [ite_eq_right (by simp only [R, Nat.reducePow] at *; omega)]
    · intro err
      have large : R ≤ y := by
        split at err
        · contradiction
        · omega
      let a := y/R
      let b := y%R
      have ha : a ≤ H := by simp only [a,R,H,P,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd] at *; omega
      have hb : b < R := Nat.mod_lt y (by decide)
      have repr : a*R+b = y := by rw [Nat.mul_comm,Nat.add_comm]; exact Nat.mod_add_div y R
      exact ⟨a,b,by omega,hb,by rw [repr,Nat.mod_eq_of_lt hy],
        by split <;> rw [Nat.mod_eq_of_lt (by omega)] <;> simp only [R,H,P,Nat.reducePow,Nat.reduceMul,Nat.reduceAdd,Nat.reduceSub] at * <;> omega,by simp only [R,Nat.reducePow] at *; omega⟩

theorem sound_complete (g : Graph) (ok : Capped g) (v : Nat → Nat)
    (run : FieldRun g v) (out : Option Nat) :
    Split (v g.root) out ↔ out = checked g g.root := by
  rw [exact_field g ok v run _ (Nat.le_refl _),
      split_spec _ (no_wrap g ok _ (Nat.le_refl _)).2, stop g ok.toClosed]

#print axioms Wide.sound_complete
#print axioms Wide.earlier_failure
end Wide

namespace Subtotal
open Region Wide

-- Unrestricted summands have zero narrow subtotal. Every bounded term
-- carries inclusive bounds, including nonzero lower endpoints.
structure Term where
  pivot : Option Nat
  lo : Nat
  value : Nat
  hi : Nat

def Term.valid (t : Term) : Prop :=
  t.lo ≤ t.value ∧ t.value ≤ t.hi ∧ t.hi < R ∧ t.pivot.getD 0 < R

def Term.total (t : Term) := t.pivot.getD 0 + t.value

-- A missing term can be read as a certified zero with both endpoints 0.
-- The implementation omits that addition, forwarding the narrow input.
def Merge (x y z : Term) : Prop :=
  (x.pivot = none ∨ y.pivot = none) ∧ z.pivot = x.pivot.or y.pivot ∧
  z.lo = x.lo+y.lo ∧ z.hi = x.hi+y.hi ∧ z.hi < R ∧
  z.value = (x.value+y.value)%P

theorem combine (x y z : Term) (a : x.valid) (b : y.valid) (ok : Merge x y z) :
    z.valid ∧ z.total = x.total+y.total := by
  obtain ⟨one,p,l,h,cap,v⟩ := ok
  unfold Term.valid at *
  unfold Term.total
  have bound : R < P := by decide
  rw [Nat.mod_eq_of_lt (by omega)] at v
  rw [p]
  rcases one with e|e
  · simp [e] at *
    omega
  · cases q : x.pivot <;> simp [q,e] at * <;> omega

def Rel (t : Nat → Term) (a : Arg) (s : Term) : Prop :=
  match a with
  | .input v => s.valid ∧ s.total = v
  | .prior k => s = t k

def Plan (g : Graph) (t : Nat → Term) : Prop :=
  ∀ i ≤ g.root, ∃ x y, Rel t (g.left i) x ∧ Rel t (g.right i) y ∧ Merge x y (t i)

theorem exact_sum (g : Graph) (ok : Closed g) (t : Nat → Term) (plan : Plan g t)
    (i : Nat) (hi : i ≤ g.root) : (t i).valid ∧ (t i).total = g.val i := by
  induction i using Nat.strongRecOn with
  | ind i ih =>
    have arg (a : Arg) (hs : Arg.safe g.limit i a) (s : Term) (hr : Rel t a s) :
        s.valid ∧ s.total = Arg.eval g.val a := by
      cases a with
      | input => exact hr
      | prior k =>
        have hk : k < i := hs
        have e : s = t k := hr
        rw [e]
        exact ih k hk (by omega)
    obtain ⟨x,y,l,r,merge⟩ := plan i hi
    have a := arg _ (ok.lhs i hi) x l
    have b := arg _ (ok.rhs i hi) y r
    rw [ok.semantics i hi, ← a.2, ← b.2]
    exact combine x y (t i) a.1 b.1 merge

theorem checked_add (g : Graph) (ok : Closed g) (t : Nat → Term)
    (plan : Plan g t) (p : Nat) (root : (t g.root).pivot = some p) :
    let sum := p + (t g.root).value
    (if sum < R then some sum else none) = checked g g.root := by
  have h := (exact_sum g ok t plan g.root (by omega)).2
  simp only [Term.total,root,Option.getD_some] at h
  rw [Wide.stop g ok, ← h]

-- The subtraction recognizer accepts only left spines with unsigned
-- subtrahends. A failed check stops execution immediately.
def sequential : Nat → List Nat → Option Nat
  | p, [] => some p
  | p, x::rest => if x ≤ p then sequential (p-x) rest else none

theorem checked_sub (p : Nat) (xs : List Nat) :
    sequential p xs = if xs.sum ≤ p then some (p-xs.sum) else none := by
  induction xs generalizing p with
  | nil => simp [sequential]
  | cons x xs ih =>
    rw [sequential, List.sum_cons, ih]
    by_cases h : x ≤ p
    · rw [ite_eq_left h]
      by_cases f : xs.sum ≤ p-x
      · rw [ite_eq_left f, ite_eq_left (by omega), Nat.sub_sub]
      · rw [ite_eq_right f, ite_eq_right (by omega)]
    · rw [ite_eq_right h, ite_eq_right (by omega)]

theorem sub_no_wrap (xs : List Nat) (cap : xs.sum < R) :
    xs.foldl (fun a b => (a+b)%P) 0 = xs.sum := by
  have more (n : Nat) (ys : List Nat) (h : n+ys.sum < R) :
      ys.foldl (fun a b => (a+b)%P) n = n+ys.sum := by
    induction ys generalizing n with
    | nil => simp
    | cons y ys ih =>
      have bound : R < P := by decide
      simp only [List.sum_cons] at h
      rw [List.foldl_cons, Nat.mod_eq_of_lt (by omega), ih _ (by omega), List.sum_cons]
      omega
  simpa using more 0 xs (by omega)

#print axioms Subtotal.checked_add
#print axioms Subtotal.checked_sub
#print axioms Subtotal.sub_no_wrap
end Subtotal

namespace Subtotal
open Region

-- Terminal checked u128 branches on the subtotal plan. The compiler
-- keeps these existing operations. In either error arm the wrapped
-- answer is ignored, but producing a valid range-check is mandatory.
def CheckedAdd (x t : Nat) : Option Nat → Prop
  | some v => v = (x+t)%P ∧ v < R
  | none => ∃ r, r < R ∧ (x+t)%P = (r+R)%P

def CheckedSub (x t : Nat) : Option Nat → Prop
  | some v => x = (v+t)%P ∧ v < R
  | none => ∃ y, y < P ∧ x = (y+t)%P ∧ (y+R)%P < R

theorem add_branch (x t : Nat) (hx : x < R) (ht : t < R) (out : Option Nat) :
    CheckedAdd x t out ↔ out = if x+t < R then some (x+t) else none := by
  have hp : R + R < P := by decide
  cases out with
  | some v =>
    simp only [CheckedAdd,Nat.mod_eq_of_lt (show x+t<P by omega)]
    split <;> simp_all
  | none =>
    simp only [CheckedAdd,Nat.mod_eq_of_lt (show x+t<P by omega)]
    constructor
    · rintro ⟨r,hr,eq⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      rw [ite_eq_right (by omega)]
    · intro e
      have large : R ≤ x+t := by split at e <;> first | contradiction | omega
      exact ⟨x+t-R,by omega,by rw [Nat.mod_eq_of_lt (by omega)]; omega⟩

theorem sub_branch (x t : Nat) (hx : x < R) (ht : t < R) (out : Option Nat) :
    CheckedSub x t out ↔ out = if t ≤ x then some (x-t) else none := by
  have hp : R + R < P := by decide
  have reduce (n : Nat) (a : P ≤ n) (b : n < P+P) : n%P = n-P := by
    rw [Nat.mod_eq_sub_mod a, Nat.mod_eq_of_lt (by omega)]
  cases out with
  | some v =>
    simp only [CheckedSub]
    constructor
    · rintro ⟨eq,hv⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      rw [ite_eq_left (by omega)]
      congr 1
      omega
    · intro e
      split at e
      · have h : v = x-t := Option.some.inj e
        exact ⟨by rw [Nat.mod_eq_of_lt (by omega)]; omega,by omega⟩
      · contradiction
  | none =>
    simp only [CheckedSub]
    constructor
    · rintro ⟨y,hy,eq,rc⟩
      have wrap : P ≤ y+R := by
        apply Classical.byContradiction; intro bad
        rw [Nat.mod_eq_of_lt (by omega)] at rc
        omega
      have wrap' : P ≤ y+t := by
        apply Classical.byContradiction; intro bad
        rw [Nat.mod_eq_of_lt (by omega)] at eq
        omega
      rw [reduce _ wrap' (by omega)] at eq
      rw [ite_eq_right (by omega)]
    · intro e
      have large : x < t := by split at e <;> first | contradiction | omega
      exact ⟨P+x-t,by omega,by rw [reduce _ (by omega) (by omega)]; omega,
             by rw [reduce _ (by omega) (by omega)]; omega⟩

#print axioms Subtotal.add_branch
#print axioms Subtotal.sub_branch
end Subtotal
