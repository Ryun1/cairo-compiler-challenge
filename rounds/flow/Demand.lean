import Std

namespace Demand

-- A variant fact must come from constructing an enum, selecting an arm, or
-- transporting an existing fact. The proof records the exact variant selector E
-- along with the source, including at intersections. A source match must
-- precede its use on an acyclic path.
variable {E : Type}

structure Program (E : Type) where
  matchAt : Nat → E → Prop
  constructs : E → Prop

inductive Fact (p : Program E) (e : E) : Nat → Prop where
  | construct {atBlock : Nat} : p.constructs e → Fact p e atBlock
  | arm {atBlock : Nat} (b : Nat) : b < atBlock → p.matchAt b e → Fact p e atBlock
  | transport {atBlock : Nat} (b : Nat) : b ≤ atBlock → Fact p e b → Fact p e atBlock
  | intersect {atBlock : Nat} : Fact p e atBlock → Fact p e atBlock → Fact p e atBlock

def potential (p : Program E) : Prop :=
  ∃ e b, p.matchAt b e ∧ (p.constructs e ∨ ∃ a, a ≠ b ∧ p.matchAt a e)

theorem origin {p : Program E} {e : E} {b : Nat} (h : Fact p e b) :
    p.constructs e ∨ ∃ a, a < b ∧ p.matchAt a e := by
  induction h with
  | construct h => exact .inl h
  | arm a lt m => exact .inr ⟨a,lt,m⟩
  | transport a le _ ih =>
    rcases ih with h | ⟨i,lt,m⟩
    · exact .inl h
    · exact .inr ⟨i,Nat.lt_of_lt_of_le lt le,m⟩
  | intersect _ _ ih _ => exact ih

theorem necessary {p : Program E} {e : E} {b : Nat}
    (m : p.matchAt b e) (h : Fact p e b) : potential p := by
  refine ⟨e,b,m,?_⟩
  rcases origin h with c | ⟨i,lt,mi⟩
  · exact .inl c
  · exact .inr ⟨i,Nat.ne_of_lt lt,mi⟩

#print axioms necessary
end Demand
