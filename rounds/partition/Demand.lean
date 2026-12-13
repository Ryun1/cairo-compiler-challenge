-- Each edge goes from a virtual definition to an earlier operand. Model
-- the reverse scan over the ordered vector of edges in Demand::resolve.
namespace Demand
abbrev Edge := Nat × Nat
abbrev Uses := Nat → Prop

def valid : List Edge → Prop
  | [] => True
  | (v,w)::es => w < v ∧ (∀ e ∈ es, v ≤ e.1) ∧ valid es

def closed (es : List Edge) (s : Uses) : Prop :=
  ∀ e ∈ es, s e.1 → s e.2

def need : List Edge → Uses → Uses
  | [], root => root
  | (v,w)::es, root => fun x => need es root x ∨ (x = w ∧ need es root v)

theorem covers (es : List Edge) (root : Uses) (x : Nat) :
    root x → need es root x := by
  induction es with
  | nil => exact id
  | cons e es ih => exact fun hx => Or.inl (ih hx)

theorem sufficient (es : List Edge) (root : Uses) (ok : valid es) :
    closed es (need es root) := by
  induction es with
  | nil => simp [closed]
  | cons e es ih =>
    obtain ⟨v,w⟩ := e
    obtain ⟨lt,ord,tail⟩ := ok
    intro edge mem used
    cases List.mem_cons.mp mem with
    | inl same =>
      subst edge
      exact Or.inr ⟨rfl,used.resolve_right (fun h => Nat.ne_of_gt lt h.1)⟩
    | inr rest =>
      have le := ord edge rest
      exact Or.inl (ih tail edge rest (used.resolve_right
        (fun h => (Nat.ne_of_gt (Nat.lt_of_lt_of_le lt le)) h.1)))

theorem minimal (es : List Edge) (root other : Uses)
    (keep : ∀ x, root x → other x) (enough : closed es other) :
    ∀ x, need es root x → other x := by
  induction es with
  | nil => exact keep
  | cons e es ih =>
    obtain ⟨v,w⟩ := e
    specialize ih (fun edge h => enough edge (List.mem_cons_of_mem _ h))
    intro x hx
    rcases hx with used | ⟨eq,src⟩
    · exact ih x used
    · subst x
      exact enough (v,w) (List.mem_cons_self ..) (ih v src)

#print axioms covers
#print axioms sufficient
#print axioms minimal
end Demand
