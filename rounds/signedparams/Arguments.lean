-- Load after signed/Signed.lean and aggregate/Product.lean.
namespace SignedArgs
open Signed Products

-- The two types have different sets of admissible integers but the
-- encoded word itself is identical. Use the existing one-slot keep
-- layout for the representation-level proof. Distinct source and
-- destination ranges are retained here to check admissibility.
def enc (a : Int) : Value := .scalar (a%P).toNat

abbrev word : Range := ⟨-(2^127), 2^127-1⟩

theorem widen (a : Int) (src dst : Range) (hx : inside src a)
    (refines : subset src dst) (width : subset dst word) :
    inside dst a ∧ (∀ b, inside dst b → enc a = enc b → a = b) := by
  simp only [inside,subset] at *
  refine ⟨by omega, ?_⟩
  intro b hb eq
  apply Signed.unique a b (by omega) (by omega)
  simp only [enc,Value.scalar.injEq] at eq
  have h : P ≠ 0 := by decide
  have := Int.emod_nonneg a h
  have := Int.emod_nonneg b h
  omega

inductive Input : Layout → Value → List Value → Prop where
  | ordinary {l v vs} : Valid l v vs → Input l v vs
  | lifted (x y : Int) (src dst : Range)
      (hx : inside src x) (hy : inside dst y)
      (refines : subset src dst) (width : subset dst word)
      (sameSlot : enc x = enc y) : Input .keep (enc y) [enc x]
  | pair {l r a b xs ys} : Input l a xs → Input r b ys →
      Input (.cons l r) (.cons a b) (xs ++ ys)

theorem layout {l v vs} (h : Input l v vs) : Valid l v vs := by
  induction h with
  | ordinary old => exact old
  | lifted x y src dst hx hy refines width sameSlot =>
    have := (widen _ _ _ hx refines width).2 y hy sameSlot
    subst y
    exact Valid.keep _
  | pair _ _ left right => exact Valid.cons left right

theorem preserves {l v vs} (h : Input l v vs) (body : Body l) (fuel : Nat) (state : Value) :
    specialized body fuel ⟨v, vs, layout h⟩ state = plain body fuel ⟨v, vs, layout h⟩ state := by
  rw [Products.calls]

#print axioms SignedArgs.widen
#print axioms SignedArgs.preserves
end SignedArgs
