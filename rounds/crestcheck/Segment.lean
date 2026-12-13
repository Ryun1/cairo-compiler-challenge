-- Bridge the source-level certificate to the affine comparisons checked on word traces.
namespace Billing
open Signed

abbrev Amount := { z : Int // 0 ≤ z ∧ z ≤ 255 }

inductive Arg where
  | a | b | literal (n : Nat)
abbrev Row := Bool × Arg

structure Form where
  a : Int
  b : Int
  k : Int
  deriving DecidableEq

def eval (f : Form) (x y : Amount) := f.a*x.val + f.b*y.val + f.k

def coeff (r : Row) : Form :=
  let sign : Int := if r.1 then 1 else -1
  match r.2 with
  | .a => ⟨sign,0,0⟩
  | .b => ⟨0,sign,0⟩
  | .literal n => ⟨0,0,sign*n⟩

def lo (r : Row) : Int := match r.2 with
  | .literal n => if r.1 then n else -(n:Int)
  | _ => if r.1 then 0 else -255

def hi (r : Row) : Int := match r.2 with
  | .literal n => if r.1 then n else -(n:Int)
  | _ => if r.1 then 255 else 0

theorem bounds (x y : Amount) (r : Row) :
    lo r ≤ eval (coeff r) x y ∧ eval (coeff r) x y ≤ hi r ∧
    (r.1=false → eval (coeff r) x y ≤ 0) := by
  have hx := x.property
  have hy := y.property
  rcases r with ⟨flag,arg⟩
  cases flag <;> cases arg <;> simp [lo,hi,eval,coeff] <;> omega

def motion (x y : Amount) (r : Row) : Crest.Move :=
  ⟨r.1,eval (coeff r) x y,lo r,(bounds x y r).1,(bounds x y r).2.2⟩

def combine (op : Op) (s t : Form) : Form :=
  ⟨run op s.a t.a,run op s.b t.b,run op s.k t.k⟩

def sum : List Row → Form
  | [] => ⟨0,0,0⟩
  | a::as => combine .add (coeff a) (sum as)

theorem aff (op : Op) (s t : Form) (x y : Amount) :
    eval (combine op s t) x y = run op (eval s x y) (eval t x y) := by
  cases op <;> simp [eval,combine,run,Int.add_mul,Int.sub_mul] <;> omega

theorem value (xs : List Row) (x y : Amount) :
    eval (sum xs) x y = Crest.offset (xs.map (motion x y)) := by
  induction xs with
  | nil => simp [eval,sum,Crest.offset]
  | cons a as ih =>
    rw [sum,aff,ih]
    simp [run,Crest.offset,motion]

theorem ceiling (xs : List Row) (x y : Amount) :
    Crest.offset (xs.map (motion x y)) ≤ (xs.map hi).sum := by
  induction xs with
  | nil => simp [Crest.offset]
  | cons a as ih =>
    have h := (bounds x y a).2.1
    simp [Crest.offset,motion] at ih ⊢
    omega

-- Test all cuts, including both trivial ones. No rounding, checked
-- integer arithmetic or reuse of the optimizer's running maximum.
def inspect (limit : Int) (xs : List Row) :=
  (List.range (xs.length+1)).all fun i =>
    let part := xs.take i
    decide (0≤(part.map lo).sum ∧ (part.map lo).sum≤(xs.map lo).sum ∧
            (part.map hi).sum ≤ limit)

theorem cut (limit : Int) (xs : List Row) (valid : inspect limit xs = true)
    (i : Nat) (n : i≤xs.length) :
    0 ≤ ((xs.take i).map lo).sum ∧ ((xs.take i).map lo).sum ≤ (xs.map lo).sum ∧
    ((xs.take i).map hi).sum ≤ limit := by
  obtain h := List.all_eq_true.mp valid i (List.mem_range.mpr (by omega))
  simpa using h

def Valid (op : Op) (limit : Int) (s t : Form) (xs : List Row) :=
  ∀ (x y : Amount) (p : Int) (r : Range), inside r (p + eval s x y) →
    Crest.eval op r (p + eval s x y) (xs.map (motion x y)) =
      Crest.tag true (checked r (p + eval t x y)) ∧
    ∀ i, i≤xs.length → 0≤eval (sum (xs.take i)) x y ∧ eval (sum (xs.take i)) x y≤limit

theorem certify (op : Op) (limit : Int) (s t : Form) (xs : List Row)
    (valid : inspect limit xs = true) (affine : combine op s (sum xs) = t) :
    Valid op limit s t xs := by
  intro x y p r start
  have proof : Crest.certified (xs.map (motion x y)) := by
    intro a b eq
    have n : a.length ≤ xs.length := by
      have h := congrArg List.length eq
      simp at h
      omega
    have e : a = (xs.take a.length).map (motion x y) := by
      rw [List.map_take,←eq,List.take_left]
    have c := cut limit xs valid a.length n
    have d : Crest.floorSum a = ((xs.take a.length).map lo).sum := by
      conv => lhs; rw [e]
      simp [Crest.floorSum,motion,Function.comp_def]
    rw [d]
    simpa [Crest.floorSum,motion,Function.comp_def] using And.intro c.1 c.2.1
  constructor
  · rw [Crest.fuse op r _ _ start proof,←affine,aff,←value]
    cases op <;> simp [run,Int.add_assoc,Int.add_sub_assoc]
  · intro i n
    rw [value]
    have c := cut limit xs valid i n
    constructor
    · apply Int.le_trans _ (Crest.bounds _)
      simpa [Crest.floorSum,motion,Function.comp_def] using c.1
    · exact Int.le_trans (ceiling _ _ _) c.2.2

#print axioms certify
end Billing
