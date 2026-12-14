namespace ReplayCorrelation
open Normalize Signed Correlated Crest

-- Recompute the maximum independently from the coefficient map.
def maximum (lo hi : Env) (ts : List Input) := minimum hi lo ts

def safe (lo hi : Env) (cap : Int) (xs : List Input) :=
  decide (0 ≤ minimum lo hi xs ∧ maximum lo hi xs ≤ cap)

def scan (lo hi : Env) (cap : Int) (left right : List Input) : Bool :=
  safe lo hi cap left && safe lo hi cap right &&
    match right with
    | [] => true
    | x :: rest => scan lo hi cap (left ++ [x]) rest

def accept (lo hi : Env) (cap a b : Int) (xs : List Input) :=
  decide (a = minimum lo hi xs ∧ b = maximum lo hi xs ∧ 0 ≤ a ∧ a ≤ b ∧ b ≤ cap) &&
    scan lo hi cap [] xs

theorem cut (lo hi : Env) (cap : Int) (xs ys zs : List Input)
    (h : scan lo hi cap xs (ys ++ zs)) :
    0 ≤ minimum lo hi (xs ++ ys) ∧ 0 ≤ minimum lo hi zs := by
  induction ys generalizing xs with
  | nil =>
    simp only [List.nil_append] at h
    rw [scan.eq_def] at h
    simp only [Bool.and_eq_true,safe,decide_eq_true_eq] at h
    simpa using And.intro h.1.1.1 h.1.2.1
  | cons y ys ih =>
    simp only [List.cons_append, scan, Bool.and_eq_true] at h
    simpa using ih (xs ++ [y]) h.2

theorem accepted (lo hi e : Env) (box : ∀ i, lo i ≤ e i ∧ e i ≤ hi i)
    (cap a b : Int) (s : List (Entry e)) (ok : accept lo hi cap a b (s.map Entry.input))
    (op : Op) (r : Range) (x : Int) (start : inside r x) (k : Int → Result) :
    bind (eval op r x (s.map Entry.movement)) k =
    bind (tag true (checked r (run op x (grouped e (collect (s.map Entry.input) 0 []))))) k := by
  apply sharedCheck lo hi e box s _ op r x start k
  intro l u h
  subst s
  simp only [accept, Bool.and_eq_true, List.map_append] at ok
  simpa using cut lo hi cap [] (l.map Entry.input) (u.map Entry.input) ok.2

#print axioms cut
#print axioms accepted
end ReplayCorrelation
