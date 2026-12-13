-- Abstract the continuation's live inputs, result and observable effects
-- as arbitrary values. The first edge only carries an unchanged tag.
namespace Tail

variable {S X Y A : Type}

def dispatch (s : S) (tag : Sum X Y) (pack : S → S)
    (left : S → X → A) (right : S → Y → A) : A :=
  match tag with
  | .inl x => left (pack s) x
  | .inr y => right (pack s) y

theorem direct (s : S) (tag : Sum X Y) (pack : S → S)
    (left : S → X → A) (right : S → Y → A)
    (fallback : S → Y → S × Sum X Y) :
    (let incoming := match tag with
       | .inl _ => (s, tag)
       | .inr y => fallback s y
     dispatch incoming.1 incoming.2 pack left right) =
    match tag with
    | .inl x => left (pack s) x
    | .inr y =>
        let incoming := fallback s y
        dispatch incoming.1 incoming.2 pack left right := by
  cases tag <;> rfl

-- The release queue fixture has an unsigned 16-bit element and checked
-- u64 accumulator. The admitted RC witness characterizes the chosen arm
-- even if the unsigned overflow hint is malicious.
abbrev P : Nat := 2^251 + 17*2^192 + 1
abbrev M : Nat := 2^64
abbrev H : Nat := 2^128

theorem witnesses (s v : Nat) (hs : s < M) (hv : v < 2^16) :
    ((s + v + (H-M)) % P < H ↔ s + v < M) ∧
    ((s + v + (P-M)) % P < H ↔ M ≤ s + v) ∧
    (s + v) % P = s + v := by
  unfold M H P at *
  omega

#print axioms direct
#print axioms witnesses
end Tail
