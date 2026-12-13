-- Arbitrary witnesses, unrelated to the honest division hint. A terminal
-- edge uses a raw range check. Every internal edge uses a checked child.
namespace Forest

abbrev W : Nat := 2^128
abbrev M : Nat := 2^250
abbrev prime : Nat := 2^251 + 17*2^192 + 1

structure Witness where
  d : Nat
  q : Nat
  r : Nat
  shifted : Nat
  product : Nat

inductive Tree where
  | raw
  | split (w : Witness) (quotient remainder : Tree)

def bound : Tree → Nat
  | .raw => W
  | .split w l _ => bound l * w.d

def safe : Tree → Prop
  | .raw => True
  | .split w l r => 0 < w.d ∧ w.d ≤ W ∧ bound l * w.d ≤ M ∧ safe l ∧ safe r

-- A full site checks q,r and shifted. A shortened site always checks
-- shifted, and uses the corresponding subtrees to constrain q and r.
def accept (full : Bool) (x : Nat) : Tree → Prop
  | .raw => x < W
  | .split w l r =>
    (full = true → w.q < W ∧ w.r < W) ∧
    w.shifted = (w.r + (W - w.d)) % prime ∧ w.shifted < W ∧
    w.product = (w.q * w.d) % prime ∧ x = (w.product + w.r) % prime ∧
    accept full w.q l ∧ accept full w.r r

theorem cap (t : Tree) (hs : safe t) : bound t ≤ M := by
  cases t with
  | raw => decide
  | split w l r => exact hs.2.2.1

-- This direction never assumes that any intermediate q or r is typed.
theorem recover (t : Tree) (x : Nat) (hs : safe t) (ok : accept false x t) :
    x < bound t ∧ (x < W → accept true x t) := by
  induction t generalizing x with
  | raw => exact ⟨ok,fun h => h⟩
  | split w l r il ir =>
    rw [safe] at hs
    obtain ⟨pos,small,limit,sl,sr⟩ := hs
    rw [accept] at ok
    obtain ⟨_,es,hr,ep,ex,left,right⟩ := ok
    obtain ⟨ql,tl⟩ := il w.q sl left
    obtain ⟨rr,tr⟩ := ir w.r sr right
    have rlim := cap r sr
    have gap : M + W < prime := by decide
    have shifted : w.r + (W - w.d) < prime := by omega
    have remainder : w.r < w.d := by
      rw [Nat.mod_eq_of_lt shifted] at es
      omega
    have total : w.q * w.d + w.r < bound l * w.d := by
      have h := Nat.mul_le_mul_right w.d (Nat.succ_le_of_lt ql)
      rw [Nat.succ_mul] at h
      omega
    have plain := ep
    rw [Nat.mod_eq_of_lt (by omega)] at plain
    have sum := ex
    rw [plain,Nat.mod_eq_of_lt (by omega)] at sum
    rw [bound]
    refine ⟨by omega,fun typed => ?_⟩
    have hq := Nat.le_mul_of_pos_right w.q pos
    have qt : w.q < W := by omega
    have rt : w.r < W := by omega
    rw [accept]
    exact ⟨fun _ => ⟨qt,rt⟩,es,hr,ep,ex,tl qt,tr rt⟩

theorem forget (t : Tree) (x : Nat) (ok : accept true x t) : accept false x t := by
  induction t generalizing x with
  | raw => exact ok
  | split w l r il ir =>
    rw [accept] at ok ⊢
    obtain ⟨_,a,b,c,d,left,right⟩ := ok
    exact ⟨by simp,a,b,c,d,il _ left,ir _ right⟩

theorem equivalence (t : Tree) (x : Nat) (cert : safe t) (typed : x < W) :
    accept false x t ↔ accept true x t :=
  ⟨fun h => (recover t x cert h).2 typed,forget t x⟩

def nodes : Tree → Nat
  | .raw => 0
  | .split _ l r => 1 + nodes l + nodes r

def checks : Tree → Nat
  | .raw => 1
  | .split _ l r => 1 + checks l + checks r

theorem cost (t : Tree) : checks t = 2 * nodes t + 1 := by
  induction t with
  | raw => rfl
  | split w l r il ir => rw [checks,nodes]; omega

#print axioms equivalence
#print axioms cost
end Forest
