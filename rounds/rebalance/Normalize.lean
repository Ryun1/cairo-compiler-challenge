-- Load after signed semantics, Drift, Envelope and Crest.
namespace Normalize
open Signed Crest

abbrev Expr := List (Nat × Int)
abbrev Env := Nat → Int

def dot (env : Env) : Expr → Int
  | [] => 0
  | (i,k) :: xs => k * env i + dot env xs

def insert (i : Nat) (k : Int) : Expr → Expr
  | [] => [(i,k)]
  | (j,n) :: xs =>
    if j = i then (j,n+k)::xs else (j,n)::insert i k xs

theorem addTerm (e : Env) (i : Nat) (k : Int) (xs : Expr) :
    dot e (insert i k xs) = dot e xs + k * e i := by
  induction xs with
  | nil => simp [insert,dot]
  | cons x xs ih =>
    obtain ⟨j,n⟩ := x
    by_cases h : j = i
    · subst j
      simp [insert,dot,Int.add_mul]
      omega
    · simp [insert,dot,h,ih]
      omega

-- None is a signed literal. Some i is a coefficient of an immutable operand.
abbrev Input := Option Nat × Int
def weight (env : Env) : Input → Int
  | (none,k) => k
  | (some i,k) => k * env i

def collect : List Input → Int → Expr → Int × Expr
  | [], c, xs => (c,xs)
  | (none,k)::rest, c, xs => collect rest (c+k) xs
  | (some i,k)::rest, c, xs => collect rest c (insert i k xs)

theorem accumulated (env : Env) (ts : List Input) (c : Int) (xs : Expr) :
    (collect ts c xs).1 + dot env (collect ts c xs).2 =
    c + dot env xs + (ts.map (weight env)).sum := by
  induction ts generalizing c xs with
  | nil => simp [collect]
  | cons x ts ih =>
    obtain ⟨id,k⟩ := x
    cases id with
    | none =>
      simp only [collect,ih,weight,List.map_cons,List.sum_cons]
      omega
    | some i =>
      simp only [collect,ih,addTerm,weight,List.map_cons,List.sum_cons]
      omega

-- Two passes produce positive terms then negative terms. Skip zeros.
def magnitude (env : Env) (t : Nat × Int) := (t.2.natAbs : Int) * env t.1

def grouped (env : Env) (g : Int × Expr) :=
  g.1 +
  ((g.2.filter (fun p => 0 < p.2)).map (magnitude env)).sum -
  ((g.2.filter (fun p => p.2 < 0)).map (magnitude env)).sum

theorem groupedValue (env : Env) (xs : Expr) (c : Int) :
    grouped env (c,xs) = c + dot env xs := by
  induction xs with
  | nil => simp [grouped,dot]
  | cons x xs ih =>
    obtain ⟨i,k⟩ := x
    unfold grouped at ih ⊢
    by_cases pos : 0 < k
    · have h : (k.natAbs : Int) = k := by omega
      simp [dot,magnitude,pos,show ¬ k < 0 by omega,h] at ih ⊢
      omega
    by_cases neg : k < 0
    · have h : (k.natAbs : Int) = -k := by omega
      simp [dot,magnitude,pos,neg,h,Int.neg_mul] at ih ⊢
      omega
    have h : k = 0 := by omega
    subst k
    simpa [dot] using ih

theorem normalize (env : Env) (ts : List Input) :
    grouped env (collect ts 0 []) = (ts.map (weight env)).sum := by
  have h := accumulated env ts 0 []
  rw [← Prod.eta (collect ts 0 []), groupedValue]
  simpa [dot] using h

-- The new representation is justified only after the original segment
-- is certified. No assumption about the safety of a reordered source.
theorem check (env : Env) (ts : List Input) (s : List Move)
    (same : ts.map (weight env) = s.map Move.value)
    (cap : Range) (op : Op) (x : Int) (h : inside cap x) (ok : certified s)
    (k : Int → Result) :
    bind (eval op cap x s) k =
    bind (tag true (checked cap (run op x (grouped env (collect ts 0 []))))) k := by
  rw [normalize,same]
  exact Crest.compose op cap x s h ok k

#print axioms addTerm
#print axioms accumulated
#print axioms groupedValue
#print axioms normalize
#print axioms check
end Normalize
