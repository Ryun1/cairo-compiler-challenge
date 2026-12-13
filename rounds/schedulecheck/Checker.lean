-- Load after the signed semantics and Crest. Check span boundaries
-- with mathematical integers, independently of the Rust search costs.
namespace Schedule
open Signed Crest

structure Bound where
  forward : Bool
  lo : Int
  hi : Int

def lower (b : Bound) : Int := if b.forward then b.lo else -b.hi
def upper (b : Bound) : Int := if b.forward then b.hi else -b.lo

-- A concrete operand conforming to its unsigned magnitude certificate.
structure Sample where
  shape : Bound
  actual : Int
  nonnegative : 0 ≤ shape.lo
  left : shape.lo ≤ actual
  right : actual ≤ shape.hi

def movement (s : Sample) : Move where
  same := s.shape.forward
  value := if s.shape.forward then s.actual else -s.actual
  lower := lower s.shape
  bounded := by
    have a := s.left
    have b := s.right
    unfold lower
    split <;> omega
  correction := by
    intro h
    have a := s.left
    have b := s.nonnegative
    simp [h]
    omega

def check (limit final p q : Int) (bs : List Bound) : Bool :=
  decide (0 ≤ p ∧ p ≤ final ∧ p ≤ q ∧ q ≤ limit) &&
    match bs with
    | [] => true
    | b :: tail => decide (0 ≤ b.lo ∧ b.lo ≤ b.hi) &&
          check limit final (p + lower b) (q + upper b) tail

def accept (limit : Int) (bs : List Bound) : Bool :=
  (bs.length ≥ 2 && bs.length ≤ 32) &&
  (bs.head?.map Bound.forward == some true) &&
  (bs.getLast?.map Bound.forward == some true) &&
  check limit (bs.map lower).sum 0 0 bs

-- Every split of the supplied segment, including both empty sides.
theorem prefixBounds (cap total p q : Int) (a b : List Bound)
    (h : check cap total p q (a ++ b)) :
    0 ≤ p + (a.map lower).sum ∧ p + (a.map lower).sum ≤ total ∧
      q + (a.map upper).sum ≤ cap := by
  induction a generalizing p q with
  | nil =>
    simp only [List.nil_append] at h
    unfold check at h
    simp only [Bool.and_eq_true, decide_eq_true_eq] at h
    simp
    exact ⟨h.1.1,h.1.2.1,h.1.2.2.2⟩
  | cons x xs ih =>
    simp only [List.cons_append, check, Bool.and_eq_true] at h
    have step := ih (p + lower x) (q + upper x) h.2.2
    simp only [List.map_cons,List.sum_cons]
    omega

theorem reflect (cap : Int) (xs : List Sample)
    (h : accept cap (xs.map Sample.shape)) :
    certified (xs.map movement) := by
  simp only [accept, Bool.and_eq_true] at h
  intro a b split
  obtain ⟨u,v,rfl,rfl,rfl⟩ := List.map_eq_append_iff.mp split.symm
  have c := h.2
  rw [List.map_append] at c
  have e := prefixBounds _ _ _ _ _ _ c
  simpa [floorSum,movement,Function.comp_def] using And.intro e.1 e.2.1

theorem subtotal (cap : Int) (a b : List Sample)
    (h : accept cap ((a ++ b).map Sample.shape)) :
    0 ≤ offset (a.map movement) ∧ offset (a.map movement) ≤ cap := by
  have lowerBound := bounds (a.map movement)
  have upperBound : offset (a.map movement) ≤ ((a.map Sample.shape).map upper).sum := by
    clear lowerBound h
    induction a with
    | nil => simp [offset]
    | cons s rest ih =>
      have bound : (movement s).value ≤ upper s.shape := by
        have l := s.left
        have r := s.right
        simp only [movement,upper]
        split <;> omega
      simp only [offset,List.map_cons,List.sum_cons] at ih ⊢
      omega
  simp only [accept,Bool.and_eq_true,List.map_append] at h
  have e := prefixBounds _ _ _ _ _ _ h.2
  have left : 0 ≤ floorSum (a.map movement) := by
    simpa [floorSum,movement,Function.comp_def] using e.1
  exact ⟨Int.le_trans left lowerBound,Int.le_trans upperBound (by simpa using e.2.2)⟩

theorem acceptSound (cap : Int) (xs : List Sample)
    (pass : accept cap (xs.map Sample.shape)) (op : Op) (r : Range)
    (x : Int) (start : inside r x) (k : Int → Result) :
    bind (eval op r x (xs.map movement)) k =
      bind (tag true (checked r (run op x (offset (xs.map movement))))) k :=
  Crest.compose op r x _ start (reflect cap xs pass) k

#print axioms prefixBounds
#print axioms reflect
#print axioms subtotal
#print axioms acceptSound
end Schedule
