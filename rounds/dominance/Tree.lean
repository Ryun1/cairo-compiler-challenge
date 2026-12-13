import Std

namespace Dominance

-- A path is indexed by depth, with the root at depth zero. These are
-- tree assumptions, independent of whether arena IDs are sorted.
structure Tree (α : Type) where
  depth : α → Nat
  atDepth : α → Nat → α
  selfAt : ∀ x, atDepth x (depth x) = x
  level : ∀ x i, i ≤ depth x → depth (atDepth x i) = i
  prefixAt : ∀ x i j, i ≤ j → j ≤ depth x → atDepth (atDepth x j) i = atDepth x i
  root : ∀ x y, atDepth x 0 = atDepth y 0

variable {α : Type} (t : Tree α)

def anc (a b : α) := t.depth a ≤ t.depth b ∧ t.atDepth b (t.depth a) = a

theorem path (a : α) (i : Nat) (le : i ≤ t.depth a) :
    anc t (t.atDepth a i) a := by
  simp [anc,t.level a i le,le]

theorem trans {x a b : α} (h : anc t x a) (g : anc t a b) :
    anc t x b := by
  refine ⟨Nat.le_trans h.1 g.1, ?_⟩
  rw [← t.prefixAt b _ _ h.1 g.1, g.2, h.2]

theorem below {x a b : α} (h : anc t x b) (g : anc t a b)
    (le : t.depth x ≤ t.depth a) : anc t x a := by
  refine ⟨le,?_⟩
  rw [← g.2,t.prefixAt b _ _ le g.1,h.2]

-- Lower a deeper candidate only as far as the other candidate's depth.
-- This also covers single-parent steps while aligning depths.
theorem align {a b p : α} (ap : anc t p a) (depth : t.depth b ≤ t.depth p) (x : α) :
    (anc t x a ∧ anc t x b) ↔ (anc t x p ∧ anc t x b) := by
  exact ⟨fun h => ⟨below t h.1 ap (Nat.le_trans h.2.1 depth), h.2⟩,
         fun h => ⟨trans t h.1 ap,h.2⟩⟩

-- Two unequal jump targets at the same height cannot skip a common
-- ancestor. If the targets coincide the implementation advances only
-- one edge, which is also covered by the final theorem below.
theorem distinct {a b p q : α} (pa : anc t p a) (qb : anc t q b)
    (same : t.depth p = t.depth q) (ne : p ≠ q)
    {x : α} (xa : anc t x a) (xb : anc t x b) : t.depth x < t.depth p := by
  apply Classical.byContradiction
  intro h
  have px := below t pa xa (by omega)
  have qx := below t qb xb (by omega)
  exact ne (by rw [← px.2,same,qx.2])

theorem skip {a b p q : α} (pa : anc t p a) (qb : anc t q b)
    (same : t.depth p = t.depth q) (ne : p ≠ q) (x : α) :
    (anc t x a ∧ anc t x b) ↔ (anc t x p ∧ anc t x q) := by
  constructor
  · rintro ⟨xa,xb⟩
    have h := distinct t pa qb same ne xa xb
    exact ⟨below t xa pa (by omega), below t xb qb (by omega)⟩
  · exact fun h => ⟨trans t h.1 pa,trans t h.2 qb⟩

theorem parent {a b p q : α} (pa : anc t p a) (qb : anc t q b)
    (da : t.depth a = t.depth p + 1) (db : t.depth b = t.depth q + 1)
    (same : t.depth a = t.depth b) (ne : a ≠ b) (x : α) :
    (anc t x a ∧ anc t x b) ↔ (anc t x p ∧ anc t x q) := by
  constructor
  · rintro ⟨xa,xb⟩
    have h := distinct t (a:=a) (b:=b) ⟨Nat.le_refl _,t.selfAt a⟩ ⟨Nat.le_refl _,t.selfAt b⟩ same ne xa xb
    exact ⟨below t xa pa (by omega), below t xb qb (by omega)⟩
  · exact fun h => ⟨trans t h.1 pa,trans t h.2 qb⟩

-- Transitive closure of the allowed reductions. At convergence, the
-- meet is exactly the set intersection on every query, including joins
-- with duplicate predecessors.
inductive Trace : α → α → α → Prop where
  | done (a : α) : Trace a a a
  | step {a b p q r : α}
      (eq : ∀ x, (anc t x a ∧ anc t x b) ↔ (anc t x p ∧ anc t x q))
      (next : Trace p q r) : Trace a b r

theorem meet {a b r : α} (run : Trace t a b r) (x : α) :
    anc t x r ↔ (anc t x a ∧ anc t x b) := by
  induction run with
  | done => simp
  | step eq _ ih => exact ih.trans (eq x).symm

#print axioms Dominance.align
#print axioms Dominance.skip
#print axioms Dominance.parent
#print axioms Dominance.meet
end Dominance

namespace Dominance
variable {α : Type} (t : Tree α)

-- A node reserves its first point and partitions the remaining points
-- into disjoint child allocations. All labels below concern live nodes.
structure Boxes where
  start : α → Nat
  stop : α → Nat
  nonempty : ∀ a, start a < stop a
  nested : ∀ a b, anc t a b → start a ≤ start b ∧ stop b ≤ stop a
  strict : ∀ a b, anc t a b → t.depth a < t.depth b → start a < start b
  siblings : ∀ a b k, t.depth a = k+1 → t.depth b = k+1 →
    t.atDepth a k = t.atDepth b k → a ≠ b →
    stop a ≤ start b ∨ stop b ≤ start a

variable (r : Boxes t)

def within (a : α) (p : Nat) := r.start a ≤ p ∧ p < r.stop a

theorem liftPoint {a b : α} {p : Nat} (h : anc t a b) (pt : within t r b p) :
    within t r a p := by
  have := r.nested a b h
  unfold within at *
  omega

theorem sameLevel (k : Nat) (a b : α) (p : Nat)
    (da : t.depth a = k) (db : t.depth b = k)
    (pa : within t r a p) (pb : within t r b p) : a = b := by
  induction k generalizing a b with
  | zero =>
    have h := t.root a b
    rw [← da, t.selfAt a, da, ← db, t.selfAt b] at h
    exact h
  | succ k ih =>
    have ha := path t a k (by omega)
    have hb := path t b k (by omega)
    have h := ih _ _ (t.level a k (by omega)) (t.level b k (by omega))
        (liftPoint t r ha pa) (liftPoint t r hb pb)
    apply Classical.byContradiction
    intro ne
    have split := r.siblings a b k da db h ne
    unfold within at *
    omega

theorem query (a b : α) :
    within t r a (r.start b) ↔ anc t a b := by
  have hb : within t r b (r.start b) := ⟨Nat.le_refl _,r.nonempty b⟩
  constructor
  · intro ha
    by_cases h : t.depth a ≤ t.depth b
    · exact ⟨h,sameLevel t r _ _ _ _ (t.level b _ h) rfl (liftPoint t r (path t b _ h) hb) ha⟩
    · have le : t.depth b ≤ t.depth a := by omega
      have prev := path t a _ le
      have eq := sameLevel t r _ _ _ _ (t.level a _ le) rfl (liftPoint t r prev ha) hb
      rw [eq] at prev
      have := r.strict b a prev (by omega)
      unfold within at ha
      omega
  · intro h
    exact liftPoint t r h hb

-- One forward allocation step. The next sibling starts at the first
-- point outside this child's half-open interval.
theorem reserve (first stop cursor size : Nat) (nonempty : 0 < size)
    (afterRoot : first < cursor) (capacity : cursor + size ≤ stop) :
    first < cursor ∧ cursor < cursor+size ∧ cursor+size ≤ stop ∧
    ∀ p, cursor ≤ p → p < cursor+size → first ≤ p ∧ p < stop ∧ ¬ cursor+size ≤ p := by
  refine ⟨afterRoot, by omega, capacity, ?_⟩
  intro p h1 h2
  omega

#print axioms Dominance.query
#print axioms Dominance.reserve
end Dominance
