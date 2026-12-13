import Std

namespace Split

local notation "p" => (2^251 + 17 * 2^192 + 1 : Nat)
local notation "rc" => (2^128 : Nat)
local notation "word" => (2^32 : Nat)
local notation "limb" => (2^64 : Nat)

-- Each seven-line divmod group reserves four AP cells: arbitrary q, r
-- (even if the hint is dishonest), biased r and q*d. The range check
-- builtin constrains r, the biased cell and q in that order.
def accepts (x q r d : Nat) : Prop :=
  r < rc ∧ (r + (rc - d)) % p < rc ∧ q < rc ∧
  x = ((q * d) % p + r) % p

-- This proves completeness as well: the intended witness satisfies all
-- constraints. No unproved relation between a hint and its output is used.
theorem unique (x q r d : Nat) (hx : x < rc) (hd : 1 < d) (small : d ≤ limb) :
    accepts x q r d ↔ q = x / d ∧ r = x % d := by
  have hpos : 0 < d := by omega
  have red : ∀ a b : Nat, a < rc → b < rc →
      (accepts x a b d ↔ b < d ∧ x = a * d + b) := by
    intro a b ha hb
    have prod := Nat.mul_le_mul (Nat.le_of_lt ha) small
    have h1 : b + (rc - d) < p := by omega
    have h2 : a * d < p := by omega
    have h3 : a * d + b < p := by omega
    unfold accepts
    rw [Nat.mod_eq_of_lt h1, Nat.mod_eq_of_lt h2, Nat.mod_eq_of_lt h3]
    omega
  constructor
  · intro ok
    obtain ⟨hr,h⟩ := (red q r ok.2.2.1 ok.1).mp ok
    rw [h, Nat.mul_comm, Nat.add_comm]
    simp [Nat.add_mul_div_left _ _ hpos, Nat.div_eq_of_lt hr, Nat.mod_eq_of_lt hr]
  · rintro ⟨rfl, rfl⟩
    have hr := Nat.mod_lt x hpos
    apply (red _ _ (Nat.lt_of_le_of_lt (Nat.div_le_self _ _) hx) (by omega)).mpr
    exact ⟨hr, by rw [Nat.mul_comm, Nat.add_comm, Nat.mod_add_div]⟩

theorem split64 (x q r : Nat) (hx : x < limb) :
    accepts x q r word ↔ q = x / word ∧ r = x % word ∧ q < word ∧ r < word := by
  rw [unique x q r word (by omega) (by decide) (by decide)]
  omega

-- In the second group the input at AP-4 before the hint and AP-8 at the
-- reconstruction is cell zero of the first group.
theorem split128 (x top lo a b : Nat) (hx : x < rc) :
    accepts x top lo limb ∧ accepts top a b word ↔
      top = x / limb ∧ lo = x % limb ∧ a = top / word ∧ b = top % word ∧
      lo < limb ∧ a < word ∧ b < word := by
  rw [unique x top lo limb hx (by decide) (by decide)]
  constructor
  · rintro ⟨⟨h1,h2⟩,ok⟩
    have second := (split64 top a b (by omega)).mp ok
    omega
  · intro h
    exact ⟨⟨h.1,h.2.1⟩,(split64 top a b (by omega)).mpr (by omega)⟩

-- The decoder accepts only the exact two straight-line fragments. AP
-- advances by four and the range-check segment by three per group.
def group (src dst : String) (d offset : Nat) : List String :=
  [ "%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory" ++ src ++ ", " ++ toString d ++ ") %}",
    "[ap + 1] = [[fp + -4] + " ++ toString offset ++ "], ap++;",
    "[ap + 1] = [ap + 0] + " ++ toString (rc - d) ++ ", ap++;",
    "[ap + 0] = [[fp + -4] + " ++ toString (offset+1) ++ "], ap++;",
    "[ap + -3] = [[fp + -4] + " ++ toString (offset+2) ++ "], ap++;",
    "[ap + -1] = [ap + -4] * " ++ toString d ++ ";",
    dst ++ " = [ap + -1] + [ap + -3];" ]

def finish (groups : Nat) (results : List Nat) : List String :=
  [ "[ap + 0] = [fp + -4] + " ++ toString (3*groups) ++ ", ap++;",
    "[ap + 0] = 0, ap++;" ] ++
  (results.zipIdx.map fun (cell, i) =>
    "[ap + 0] = [ap + -" ++ toString (4*groups+2+i-cell) ++ "], ap++;") ++ ["ret;"]

def one : List String :=
  group "[fp + -3]" "[fp + -3]" word 0 ++ finish 1 [0,1]

def two : List String :=
  group "[fp + -3]" "[fp + -3]" limb 0 ++
  group "[ap + -4]" "[ap + -8]" word 3 ++ finish 2 [4,5,1]

#print axioms unique
#print axioms split64
#print axioms split128
end Split
