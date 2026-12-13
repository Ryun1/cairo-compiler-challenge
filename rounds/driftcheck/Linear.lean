namespace Invoice
open Checked.Signed Resolve

-- One coordinate for each independent input, followed by a separate
-- constant. Missing trailing coordinates are zero. No hash compression.
structure Affine where
  terms : List Int
  bias : Int
  deriving DecidableEq

def merge : List Int → List Int → List Int
  | [],t => t
  | s,[] => s
  | x::s,y::t => (x+y)::merge s t

def dot : List Int → List Int → Int
  | x::s,y::t => x*y + dot s t
  | _,_ => 0

def value (args : List Int) (a : Affine) := dot a.terms args + a.bias

instance : Scalars Affine where
  constant k := ⟨[],k⟩
  asInt t := if t.terms.isEmpty then some t.bias else none
  add a b := ⟨merge a.terms b.terms,a.bias+b.bias⟩
  sub a b := ⟨merge a.terms (b.terms.map Int.neg),a.bias-b.bias⟩
  product _ _ := none

theorem summing (s t xs : List Int) :
    dot (merge s t) xs=dot s xs+dot t xs := by
  induction s generalizing t xs with
  | nil => simp [merge,dot]
  | cons a s ih =>
    cases t with
    | nil => simp [merge,dot]
    | cons b t =>
      cases xs with
      | nil => simp [merge,dot]
      | cons x xs =>
        simp only [merge,dot,Int.add_mul,ih]
        omega

theorem negative (s xs : List Int) : dot (s.map Int.neg) xs= -dot s xs := by
  induction s generalizing xs with
  | nil => simp [dot]
  | cons a s ih =>
    cases xs with
    | nil => simp [dot]
    | cons x xs =>
      simp only [List.map_cons,dot,ih]
      rw [show Int.neg a = -a by rfl, Int.neg_mul]
      omega

theorem equations (a b : Affine) (args : List Int) :
    value args (Scalars.add a b) = value args a + value args b ∧
    value args (Scalars.sub a b) = value args a - value args b := by
  simp only [Scalars.add,Scalars.sub,value,summing,negative]
  omega

#print axioms equations
end Invoice
