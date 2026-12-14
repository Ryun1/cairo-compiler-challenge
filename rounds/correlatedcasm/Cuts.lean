-- After rebalancecheck/Affine. Each SSA input is one shared unknown.
namespace Reservation
open Billing Signed

def lower (f : Form) := min 0 (255*f.a) + min 0 (255*f.b) + f.k
def upper (f : Form) := max 0 (255*f.a) + max 0 (255*f.b) + f.k

theorem mono (x : Amount) (a : Int) :
    min 0 (255*a) ≤ a*x.val ∧ a*x.val ≤ max 0 (255*a) := by
  rw [Int.mul_comm a]
  by_cases h : 0 ≤ a
  · have left := Int.mul_nonneg x.property.1 h
    have right := Int.mul_le_mul_of_nonneg_right x.property.2 h
    omega
  · have neg : 0 ≤ -a := by omega
    have left := Int.mul_nonneg x.property.1 neg
    have right := Int.mul_le_mul_of_nonneg_right x.property.2 neg
    rw [Int.mul_neg] at left
    simp only [Int.mul_neg] at right
    omega

theorem box (f : Form) (x y : Amount) :
    lower f ≤ eval f x y ∧ eval f x y ≤ upper f := by
  have a := mono x f.a
  have b := mono y f.b
  simp only [lower,upper,eval]
  omega

-- Nonincremental. Each cut forms its own two polynomials, keeping
-- occurrences of the same variable together and separate variables apart.
def cuts (limit : Int) (xs : List Row) :=
  (List.range (xs.length+1)).all fun i =>
    decide (0 ≤ lower (sum (xs.take i)) ∧ 0 ≤ lower (sum (xs.drop i)) ∧
            upper (sum (xs.take i)) ≤ limit)

theorem both (limit : Int) (xs : List Row) (h : cuts limit xs = true)
    (i : Nat) (n : i ≤ xs.length) (x y : Amount) :
    (0 ≤ eval (sum (xs.take i)) x y ∧ eval (sum (xs.take i)) x y ≤ limit) ∧
    0 ≤ eval (sum (xs.drop i)) x y := by
  have a := List.all_eq_true.mp h i (List.mem_range.mpr (by omega))
  simp only [decide_eq_true_eq] at a
  have p := box (sum (xs.take i)) x y
  have q := box (sum (xs.drop i)) x y
  omega

-- At a fixed pair of inputs use the actual change itself as a tight
-- lower bound. This changes only the auxiliary proof carried by a move.
def fixed (x y : Amount) (r : Row) : Crest.Move :=
  let v := eval (coeff r) x y
  ⟨r.1,v,v,Int.le_refl _,(bounds x y r).2.2⟩

theorem observable (op : Op) (r : Range) (x y : Amount) (p : Int) (xs : List Row) :
    Crest.eval op r p (xs.map (motion x y)) = Crest.eval op r p (xs.map (fixed x y)) := by
  induction xs generalizing p with
  | nil => rfl
  | cons v vs ih =>
    simp only [List.map_cons,Crest.eval,motion,fixed]
    split
    · exact ih _
    · rfl

theorem total (x y : Amount) (xs : List Row) :
    Crest.floorSum (xs.map (fixed x y)) = eval (sum xs) x y ∧
    Crest.offset (xs.map (fixed x y)) = eval (sum xs) x y := by
  rw [value]
  simp [Crest.floorSum,Crest.offset,motion,fixed,Function.comp_def]

theorem admissible (limit : Int) (xs : List Row) (h : cuts limit xs = true)
    (x y : Amount) : Crest.certified (xs.map (fixed x y)) := by
  intro a b eq
  have n : a.length ≤ xs.length := by
    have e := congrArg List.length eq
    simp at e
    omega
  have left : (xs.take a.length).map (fixed x y) = a := by
    rw [List.map_take,←eq,List.take_left]
  have right : (xs.drop a.length).map (fixed x y) = b := by
    rw [List.map_drop,←eq,List.drop_left]
  have c := both limit xs h _ n x y
  rw [←(total x y _).1,←(total x y _).1,left,right] at c
  rw [←eq]
  simp only [Crest.floorSum,List.map_append,List.sum_append] at *
  omega

theorem valid (op : Op) (limit : Int) (s t : Form) (xs : List Row)
    (h : cuts limit xs = true) (affine : combine op s (sum xs) = t) :
    Valid op limit s t xs := by
  intro x y p r start
  constructor
  · rw [observable,Crest.fuse op r _ _ start (admissible limit xs h x y),
        (total x y xs).2,←affine,aff]
    cases op <;> simp [run,Int.add_assoc,Int.add_sub_assoc]
  · exact fun i n => (both limit xs h i n x y).1

#print axioms valid
end Reservation
