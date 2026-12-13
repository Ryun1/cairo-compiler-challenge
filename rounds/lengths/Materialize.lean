-- One source constant, arbitrary copies and interleaved consumers.
-- A copied reference is observed only by value. Stack allocation and gas
-- are counted separately, and cannot be observed by the consumers here.
namespace Materialize

inductive Event where
  | dup
  | read (slot : Nat)
  | other (slot : Nat)

def leaves : List Event → Nat
  | [] => 0
  | .read _ :: xs => leaves xs + 1
  | _ :: xs => leaves xs

def closed : Nat → List Event → Prop
  | n, [] => n = 0
  | n, .dup :: xs => 0 < n ∧ closed (n+1) xs
  | n, .read _ :: xs => 0 < n ∧ closed (n-1) xs
  | n, .other _ :: xs => closed n xs

theorem count (xs : List Event) (n : Nat) (ok : closed n xs) : n ≤ leaves xs := by
  induction xs generalizing n with
  | nil => simp [closed] at ok; omega
  | cons op xs ih =>
    cases op <;> simp only [closed,leaves] at *
    · have := ih _ ok.2; omega
    · have := ih _ ok.2; omega
    · exact ih _ ok

-- Environments and failures are arbitrary. A leaf observes the original
-- value, and a failed consumer terminates evaluation at the same point.
variable {α σ : Type}

def run (action : Nat → Option α → σ → Option σ) (read : Nat → α)
    (shared : Bool) (start : Nat) (s : σ) : List Event → Option σ
  | [] => some s
  | .dup :: xs => run action read shared start s xs
  | .read tag :: xs => do
      let t ← action tag (some (read start)) s
      run action read shared (if shared then start else start+1) t xs
  | .other tag :: xs => do
      let t ← action tag none s
      run action read shared start t xs

theorem same (action : Nat → Option α → σ → Option σ) (xs : List Event)
    (old new : Nat → α) (src dst : Nat) (s : σ)
    (values : ∀ i, i < leaves xs → old (src+i) = new dst) :
    run action old false src s xs = run action new true dst s xs := by
  induction xs generalizing s src with
  | nil => rfl
  | cons op xs ih =>
    cases op with
    | dup => exact ih _ _ values
    | other tag =>
      simp only [run]
      cases action tag none s with
      | none => rfl
      | some t => exact ih _ _ values
    | read tag =>
      have h : old src = new dst := values 0 (by simp [leaves])
      simp only [run,h]
      cases action tag (some (new dst)) s with
      | none => rfl
      | some t =>
        apply ih (src+1) t
        intro i hi
        rw [Nat.add_assoc]
        exact values (1+i) (by simp only [leaves]; omega)

theorem saves (xs : List Event) (ok : closed 1 (.dup :: xs)) :
    1 < leaves xs := count xs 2 ok.2

#print axioms same
#print axioms saves
end Materialize

namespace Materialize

-- Decoder for the two instruction forms in the observed append segment.
-- Track AP relative to entry. The array base is the original [ap-1].
-- The most recently pushed value is always at the current [ap-1].
structure Writes where
  cells : Nat
  last : Option Nat
  writes : List (Nat × Nat)
  deriving DecidableEq

def execute (s : Writes) : List Nat → Option Writes
  | [] => some s
  | w :: ws => do
    if w == 0x480680017fff8000 then
      let v :: rest := ws | none
      guard (v < 2^128)
      execute {s with cells := s.cells+1, last := some v} rest
    else
      let v ← s.last
      let idx := (w / 2^32) % 65536
      guard (s.cells < 32768 ∧ idx ≥ 32768)
      -- assert [ap-1] = [[ap-1-cells] + (idx-32768)], no AP update.
      guard (w = 0x4000 * 2^48 + idx * 2^32 + (32767-s.cells)*65536 + 32767)
      execute {s with writes := s.writes ++ [(idx-32768,v)]} ws

def initial : Writes := ⟨0,none,[]⟩

def agrees (a b : List Nat) (expected : List (Nat × Nat)) : Bool :=
  decide (execute initial a = some ⟨15,some 0,expected⟩ ∧
          execute initial b = some ⟨2,some 0,expected⟩)

-- Equality of ordered writes is sufficient for every consumer of the
-- buffer, including readers observing prefixes and early termination.
theorem equivalent (a b : List Nat) (expected : List (Nat × Nat))
    (ok : agrees a b expected) {β : Type} (consume : List (Nat × Nat) → β) :
    (execute initial a).map (fun s => consume s.writes) =
      (execute initial b).map (fun s => consume s.writes) ∧
    (execute initial a).map Writes.cells = some 15 ∧
    (execute initial b).map Writes.cells = some 2 := by
  simp only [agrees,decide_eq_true_eq] at ok
  rw [ok.1,ok.2]
  exact ⟨rfl,rfl,rfl⟩

#print axioms equivalent
end Materialize
