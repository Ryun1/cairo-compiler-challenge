import Std
namespace Products

-- Nested tuples, structs and fixed arrays are represented by ordered
-- lists of fields. An opaque argument can itself be a complete product.
inductive Value where
  | scalar (x : Nat)
  | nil
  | cons (head tail : Value)

inductive Layout where
  | keep
  | widen (bits modulus : Nat)
  | nil
  | cons (head tail : Layout)

-- The destination modulus includes both 2^width and the field prime.
-- This relation independently checks the values supplied by the caller
-- against the complete nested argument and the flattened parameter list.
inductive Valid : Layout → Value → List Value → Prop where
  | keep (v) : Valid .keep v [v]
  | widen {n m x : Nat} (fits : x < 2^n) (small : 2^n ≤ m) :
      Valid (.widen n m) (.scalar x) [.scalar x]
  | nil : Valid .nil .nil []
  | cons {l r a b xs ys} : Valid l a xs → Valid r b ys →
      Valid (.cons l r) (.cons a b) (xs ++ ys)

def restore : Layout → List Value → Option (Value × List Value)
  | .keep, v::vs => some (v,vs)
  | .widen n m, .scalar x::vs =>
    if x < 2^n ∧ 2^n ≤ m then some (.scalar (x%m),vs) else none
  | .nil, vs => some (.nil,vs)
  | .cons l r, vs => do
    let (a,rest) ← restore l vs
    let (b,tail) ← restore r rest
    return (.cons a b,tail)
  | _,_ => none

theorem exact_prefix {l v vs} (h : Valid l v vs) (suffix : List Value) :
    restore l (vs ++ suffix) = some (v,suffix) := by
  induction h generalizing suffix with
  | keep => rfl
  | nil => rfl
  | widen fits small =>
    simp [restore, fits, small, Nat.mod_eq_of_lt (Nat.lt_of_lt_of_le fits small)]
  | cons _ _ left right => simp [List.append_assoc, restore, left, right]

theorem unambiguous {l v w vs} (h : Valid l v vs) (k : Valid l w vs) : v = w := by
  have eq := (exact_prefix h []).symm.trans (exact_prefix k [])
  exact (Prod.mk.inj (Option.some.inj eq)).1

structure Args (layout : Layout) where
  original : Value
  inputs : List Value
  valid : Valid layout original inputs

inductive Observation where
  | returned (result state : Value)
  | panicked (payload state : Value)
  | timeout
  | invalid

abbrev Call (l : Layout) := Args l → Value → Observation
abbrev Body (l : Layout) := Call l → Value → Value → Observation

def plain (body : Body l) : Nat → Call l
  | 0 => fun _ _ => .timeout
  | n+1 => fun a => body (plain body n) a.original

def specialized (body : Body l) : Nat → Call l
  | 0 => fun _ _ => .timeout
  | n+1 => fun a state => match restore l a.inputs with
    | some (v,[]) => body (specialized body n) v state
    | _ => .invalid

-- An arbitrary body can return, panic, observe effects or recurse. Each
-- recursive edge must supply a witness for exactly this same layout.
theorem calls (l : Layout) (body : Body l) (n : Nat) :
    specialized body n = plain body n := by
  induction n with
  | zero => rfl
  | succ n ih =>
    funext a state
    have round := exact_prefix a.valid []
    rw [List.append_nil] at round
    simp [specialized, plain, round, ih]

#print axioms exact_prefix
#print axioms unambiguous
#print axioms calls
end Products
