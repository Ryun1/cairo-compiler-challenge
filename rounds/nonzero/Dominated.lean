namespace Dominated

-- Both success payloads arise from the same immutable source operand.
-- Even when the proofs differ, the witnesses are propositionally equal.
abbrev NZ := { d : Nat // d ≠ 0 }

theorem unique (d : Nat) (h k : d ≠ 0) : (⟨d,h⟩ : NZ) = ⟨d,k⟩ := by
  rfl

def split (x : Nat) (d : NZ) := (x/d.val, x%d.val)

variable {W V : Type}

-- The continuation may exit before the second use, panic, or modify
-- the world. It may not redefine either SSA operand.
def guarded (x d : Nat) (w : W) (fail : W → V)
    (act : Nat × Nat → W → Except V W) (last : Nat × Nat → W → V) : V :=
  if h : d ≠ 0 then
    match act (split x ⟨d,h⟩) w with
    | .error v => v
    | .ok w' =>
      if k : d ≠ 0 then last (split x ⟨d,k⟩) w' else fail w'
  else fail w

def cached (x d : Nat) (w : W) (fail : W → V)
    (act : Nat × Nat → W → Except V W) (last : Nat × Nat → W → V) : V :=
  if h : d ≠ 0 then
    let qr := split x ⟨d,h⟩
    match act qr w with
    | .error v => v
    | .ok w' => last qr w'
  else fail w

theorem reuse (x d : Nat) (w : W) (fail : W → V)
    (act : Nat × Nat → W → Except V W) (last : Nat × Nat → W → V) :
    guarded x d w fail act last = cached x d w fail act last := by
  by_cases h : d ≠ 0 <;> simp [guarded,cached,h]

theorem zero (x : Nat) (w : W) (fail : W → V)
    (act : Nat × Nat → W → Except V W) (last : Nat × Nat → W → V) :
    cached x 0 w fail act last = fail w := by simp [cached]

example : split 105 ⟨10,by decide⟩ ≠ split 105 ⟨11,by decide⟩ := by decide
#print axioms reuse
#print axioms zero
end Dominated
