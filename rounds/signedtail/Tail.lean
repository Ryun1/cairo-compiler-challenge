-- Load after Signed.lean, Product.lean and Magnitude.lean.
namespace SignedTail
open Signed

-- The tuple of returned values contains exactly one field. The panic
-- payload is arbitrary. Any observer, including a caller branching on
-- the enum tag, sees the same result.
inductive Envelope (Payload : Type) where
  | ok (tuple : Int × Unit)
  | err (payload : Payload)

def original {α : Type} (x y : Int) (fault : α) : Envelope α :=
  match signedMagnitude x y with
  | some n => .ok (n,())
  | none => .err fault

theorem direct {α β : Type} (x y : Int) (l r out : Range)
    (hx : inside l x) (hy : inside r y)
    (rect : rectangle l r out) (safe : subset out full)
    (result : Int) (typed : inside full result) (field : result%P = x%P*(y%P)%P)
    (fault : α) (observer : Envelope α → β) :
    observer (original x y fault) = observer (.ok (result,())) := by
  obtain ⟨eval,_,uniqueValue⟩ := eliminate _ _ _ _ _ hx hy rect safe
  unfold original
  rw [eval, uniqueValue result typed field]

#print axioms SignedTail.direct
end SignedTail
