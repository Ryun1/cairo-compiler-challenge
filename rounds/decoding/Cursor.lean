namespace Cursor

-- The same immutable cursor is inspected twice. K includes all effects
-- and any panic of the suffix. The decoder can consume different numbers
-- of fields before returning from its two continuations.
variable {C V A E K : Type}

def observe (keep : Bool) (old fresh : C) := if keep then fresh else old

def unfused (read : C → Option (C × V)) (body : C → V → C × (A ⊕ E))
    (empty : K) (failRead : C × (A ⊕ E))
    (accept : C → A → K) (reject : C → E → K) (s : C) :=
  match read s with
  | none => empty
  | some _ =>
    let result := match read s with
      | none => failRead
      | some (tail, value) => body tail value
    match result.2 with
    | .inl a => accept result.1 a
    | .inr e => reject result.1 e

def direct (read : C → Option (C × V)) (body : C → V → C × (A ⊕ E))
    (empty : K) (accept : C → A → K) (reject : C → E → K)
    (onAccept onReject : Bool) (s : C) :=
  match read s with
  | none => empty
  | some (tail,value) =>
    match body tail value with
    | (next,.inl a) => accept (observe onAccept s next) a
    | (next,.inr e) => reject (observe onReject s next) e

theorem fuse (read : C → Option (C × V)) (body : C → V → C × (A ⊕ E))
    (empty : K) (failRead : C × (A ⊕ E))
    (accept : C → A → K) (reject : C → E → K) (s : C)
    (onAccept onReject : Bool)
    (ha : onAccept = false → ∀ x a, accept x a = accept s a)
    (he : onReject = false → ∀ x e, reject x e = reject s e) :
    unfused read body empty failRead accept reject s =
    direct read body empty accept reject onAccept onReject s := by
  unfold unfused direct
  cases h : read s with
  | none => rfl
  | some pair =>
    obtain ⟨tail,v⟩ := pair
    cases hb : body tail v with
    | mk next result =>
      cases result with
      | inl a =>
        cases onAccept <;> simp [hb, observe] at *
        exact ha next a
      | inr e =>
        cases onReject <;> simp [hb, observe] at *
        exact he next e

abbrev B : Nat := 2^128
abbrev P : Nat := 2^251 + 17*2^192 + 1
abbrev M : Nat := 10633823966279327296825105735305134080

-- The constraint on the successful conversion and the complementary
-- witness on the failure path are taken from the emitted CASM. No
-- assumption on a less-than hint or the chosen q,r witnesses.
def good (x bump : Nat) := x < B ∧ (x + bump)%P < B

def bad (x d bump q r : Nat) :=
  q < B ∧ q ≠ B-1 ∧ r < B ∧ (r+bump)%P < B ∧
  x = ((((q*M)%P + r)%P) + d)%P

theorem narrow (x d : Nat) (h : 1 ≤ d) (hd : d ≤ M) :
    good x (B-d) ↔ x < d := by
  unfold good B M P at *
  constructor
  · rintro ⟨hx,hb⟩
    rw [Nat.mod_eq_of_lt (by omega)] at hb
    omega
  · intro hx
    rw [Nat.mod_eq_of_lt (by omega)]
    omega

theorem malformed (x d : Nat) (hx : x < P) (h : 1 ≤ d) (hd : d ≤ M) :
    (∃ q r, bad x d (B-(2*M-d+1)) q r) ↔ d ≤ x := by
  have exactRange (q r : Nat) (hq : q ≤ B-2) (hr : r < B) :
      bad x d (B-(2*M-d+1)) q r ↔ r ≤ 2*M-d ∧ x = q*M+r+d := by
    unfold bad B M P at *
    rw [Nat.mod_eq_of_lt (by omega : r + _ < _),
        Nat.mod_eq_of_lt (by omega : q * _ < _)]
    constructor
    · rintro ⟨_,_,_,hb,he⟩
      rw [Nat.mod_eq_of_lt (by omega : q * _ + r < _), Nat.mod_eq_of_lt (by omega)] at he
      omega
    · rintro ⟨hb,he⟩
      rw [Nat.mod_eq_of_lt (by omega : q * _ + r < _), Nat.mod_eq_of_lt (by omega)]
      omega
  constructor
  · rintro ⟨q,r,ok⟩
    have hq := ok.1
    have hn := ok.2.1
    obtain ⟨_,he⟩ := (exactRange q r (by unfold B at *; omega) ok.2.2.1).mp ok
    omega
  · intro ge
    by_cases small : x-d < (B-1)*M
    · refine ⟨(x-d)/M,(x-d)%M,?_⟩
      have hm := Nat.mod_lt (x-d) (by decide : M > 0)
      have he := Nat.div_add_mod (x-d) M
      rw [Nat.mul_comm] at he
      apply (exactRange _ _ (by unfold B M at *; omega) (by unfold B M at *; omega)).mpr
      unfold M at *
      omega
    · refine ⟨B-2,x-d-(B-2)*M,?_⟩
      apply (exactRange _ _ (by omega) (by unfold B M P at *; omega)).mpr
      unfold B M P at *
      omega

#print axioms fuse
#print axioms narrow
#print axioms malformed
end Cursor

namespace Cursor

-- Exactly one branch is possible for the checked addition, including
-- the original overflow continuation.
theorem overflow (x y : Nat) (hx : x < B) (hy : y < 2^64) :
    ((x+y)%P < B ↔ x+y < B) ∧
    ((x+y+P-B)%P < B ↔ B ≤ x+y) := by
  unfold P B at *
  rw [Nat.mod_eq_of_lt (by omega : x + y < _)]
  by_cases h : x+y < 2^128
  · rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · rw [show x+y+(2^251 + 17*2^192 + 1)-2^128 =
        x+y-2^128+(2^251 + 17*2^192 + 1) by omega,
        Nat.add_mod_right, Nat.mod_eq_of_lt (by omega)]
    omega

-- Symbolic ABI for the observed post-branch instruction sequences.
-- Each symbolic cell is an independent value with a constant offset.
inductive Symbol where
  | rc | gas | cursor | stop | total | checkedSum
  deriving DecidableEq
open Symbol
abbrev Cell := Symbol × Nat
abbrev Stack := List (Option Cell)
inductive Op where
  | ap (back offset : Nat)
  | fp (back offset : Nat)
  | call (pc : Nat)

def reg : Nat → Option Cell
  | 7 => some (rc, 0)
  | 3 => some (total, 0)
  | _ => none

def replay (s : Stack) : List Op → Option Stack
  | [.call 25] => some (s.take 5).reverse
  | .ap (i+1) k :: rest => do
    let (v,n) ← (s[i]?).join
    replay (some (v,n+k) :: s) rest
  | .fp i k :: rest => do
    let (v,n) ← reg i
    replay (some (v,n+k) :: s) rest
  | _ => none

-- At the branch on the flag, end is ap-3, the third field is at
-- start+2 in ap-4 and gas after withdrawal is in ap-15. A checked
-- addition introduces a hint and checked sum on the active edge.
def enter (active : Bool) : Stack :=
  (if active then [some (checkedSum,0),none] else []) ++
  [none,none,some (stop,0),some (cursor,2)] ++ List.replicate 10 none ++ [some (gas,0)]

def expected (active : Bool) : Stack :=
  [(rc, if active then 6 else 5),(gas,if active then 0 else 370),
   (cursor,3),(stop,0),(if active then checkedSum else total,0)].map some

#print axioms overflow
end Cursor
