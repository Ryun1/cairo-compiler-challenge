import Std

namespace Shared

-- Select a typed value at a join. A missing proof on even one predecessor
-- must keep the original fallible conversion.
def narrow (n limit : Nat) : Option (Fin limit) :=
  if h : n < limit then some ⟨n,h⟩ else none

def widen {lo hi : Nat} (bound : lo ≤ hi) (v : Fin lo) : Fin hi :=
  ⟨v.val, Nat.lt_of_lt_of_le v.isLt bound⟩

theorem reconstruct {lo hi : Nat} (bound : lo ≤ hi)
    (old : Fin hi) (w : Fin lo) (proof : narrow old.val lo = some w) :
    widen bound w = old := by
  unfold narrow at proof
  split at proof
  · cases proof
    rfl
  · contradiction

-- Any other consumer may use the wide value before the cast. It may
-- read, write, exit early or panic. Preserve its entire output.
theorem all_edges {ι Result : Type} {lo hi : Nat}
    (bound : lo ≤ hi) (old : ι → Fin hi) (w : ι → Fin lo)
    (proof : ∀ i, narrow (old i).val lo = some (w i))
    (consume : Fin hi → Option (Fin lo) → Result) (edge : ι) :
    consume (widen bound (w edge)) (some (w edge)) =
    consume (old edge) (narrow (old edge).val lo) := by
  rw [reconstruct bound (old edge) (w edge) (proof edge), proof edge]

example : narrow 65536 65536 = none := by decide
#print axioms all_edges
end Shared
