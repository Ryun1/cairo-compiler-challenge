-- Requires Ratio.lean. Encode the actual two-division path including
-- direct RC inequalities, return layout and the full overflow packet.
namespace Ratio.Encode
local notation "K" => (2^64 : Nat)
local notation "R" => (2^128 : Nat)
local notation "P" => (2^251 + 17 * 2^192 + 1 : Nat)

-- Integer words are recorded before canonicalization by the VM.
abbrev Words := List Int

def pack (dst a b flags : Int) : Int :=
  dst + 32768 + 65536 * (a + 32768 + 65536 * (b + 32768 + 65536 * flags))

def imm (dst a flags value : Int) : Words := [pack dst a 1 (flags+4),value]
def eq := (2^14 : Int)
def adv := (2^11 : Int)
def plus := (2^5 : Int)
def mul := (2^6 : Int)
def ret := pack (-2) (-1) (-1) (2^13+2^7+8+3)
def push := imm 0 (-1) (eq+adv+2)
def rc (dst off : Int) := pack dst (-5) off (eq+adv+2)
def bump := imm (-1) (-1) (3+2^10) 1
def advance := imm 0 (-5) (eq+adv+plus+2)
def d := (10000 : Nat)

-- q and r are hinted at [ap] and [ap+1] respectively. The three
-- RC cells hold r, r + 2^128 - divisor, and q. Both equalities
-- follow the range checks and multiplication is modulo P.
def division (rhs : Nat) (address pos : Int) : Words :=
  [rc 1 address] ++ imm 1 0 (eq+adv+plus) (R-rhs : Nat) ++
  [rc 0 (address+1), rc (-3) (address+2)] ++
  imm (-1) (-4) (eq+mul) rhs ++ [pack pos (-1) (-3) (eq+plus+16)]

def down : Words :=
  imm 0 (-1) (adv+2+2^9) 7 ++
  imm (-5) 0 (eq+adv+plus) K ++ [pack (-1) (-5) 3 (eq+2)] ++
  imm (-1) (-1) (3+2^8) 25 ++ imm 0 (-5) (eq+adv+plus) (R-K : Nat) ++
  [pack (-1) (-5) 3 (eq+2)] ++ bump

def success : Words :=
  imm 0 (-11) (eq+adv+mul) K ++ advance 7 ++ push 0 ++ push 0 ++
  [pack 0 (-4) (-8) (eq+adv+plus+16),ret]

def ascii (s : String) : Nat := s.toList.foldl (fun v c => v * 256 + c.toNat) 0

def packet : List Nat :=
  [0x46a6158a16a947e5916b2a2ca68501a45e93d7110e81aa2d6438b1c57c879a3,
   1, ascii "Commission is too large, expect", ascii "ed to fit in u128", 17]

def failure : Words :=
  bump ++ packet.zipIdx.flatMap (fun (x,i) =>
    push x ++ [pack (-1) (-2-(i:Int)) i eq]) ++
  advance 4 ++ push 1 ++ [pack 0 (-1) (-8) (eq+adv+2+16)] ++
  imm 0 (-9) (eq+adv+plus) 5 ++ [ret]

def words (up : Bool) : Words :=
  [pack 0 (-4) (-3) (eq+adv+mul+2+8)] ++
  (if up then imm 0 (-1) (eq+adv+plus) (d-1 : Nat) else []) ++
  division (d*K) 0 (-5) ++ down ++ division d 4 (-10) ++ success ++ failure

def pcs (up : Bool) : List (Nat × Nat) :=
  let n := if up then 3 else 1
  [(n,1),(n+8,1),(n+20,1),(n+38,1)]

def hints : List String :=
  let divmod (i rhs : Nat) := "%{ (memory[ap + 0], memory[ap + 1]) = divmod(memory[ap + -" ++
    toString i ++ "], " ++ toString rhs ++ ") %}"
  [divmod 1 (d*K), "%{ memory[ap + 0] = " ++ toString R ++
     " <= (memory[ap + -4] + -" ++ toString K ++ ") % PRIME %}",
   divmod 6 d, "%{ memory[ap + 0] = segments.add() %}"]

-- Lift the actual field equations and the concrete second RC.
def divRC (a rhs q r : Nat) : Prop :=
  r < R ∧ (r + (R-rhs)) % P < R ∧ q < R ∧ ((rhs*q)%P + r)%P = a

theorem exactRC (a rhs q r : Nat) (small : rhs < R) :
    divRC a rhs q r ↔ constraints a rhs q r := by
  unfold divRC constraints
  rw [Nat.mod_add_mod]
  constructor
  · rintro ⟨hr,rc,hq,n⟩
    rw [Nat.mod_eq_of_lt (by omega)] at rc
    refine ⟨hr,⟨rhs-r-1,by omega,?_⟩,hq,n⟩
    rw [Nat.mod_eq_of_lt (by omega)]
    omega
  · rintro ⟨hr,⟨c,hc,h⟩,hq,n⟩
    rw [Nat.mod_eq_of_lt (by omega)] at h
    exact ⟨hr,by rw [Nat.mod_eq_of_lt (by omega)]; omega,hq,n⟩

def lifted (a : Nat) (out : Option Nat) : Prop :=
  ∃ h r, divRC a (d*K) h r ∧
    (((h+(P-K))%P < R ∧ out = none) ∨
     ((h+(R-K))%P < R ∧ ∃ low rem, divRC r d low rem ∧ out = some (((h*K)%P+low)%P)))

theorem verified (x y : Nat) (hx : x < R) (hy : y < 65536)
    (up : Bool) (out : Option Nat) :
    lifted (((x*y)%P + if up then d-1 else 0)%P) out ↔
    source x y d up = some out := by
  have valid : Inputs x y d := ⟨hx,by omega,by decide,by decide⟩
  have bound := Ratio.bound valid
  have prime : numerator x y d up < P := by
    unfold numerator
    split <;> omega
  rw [Nat.mod_add_mod]
  change lifted (numerator x y d up % P) out ↔ _
  rw [Nat.mod_eq_of_lt prime, ← fused valid]
  unfold lifted two
  simp only [exactRC _ _ _ _ (show d*K < R by decide), exactRC _ _ _ _ (show d < R by decide)]
  apply exists_congr; intro h
  apply exists_congr; intro r
  apply and_congr_right; intro high
  apply or_congr_right
  apply and_congr_right; intro _
  apply exists_congr; intro low
  apply exists_congr; intro rem
  apply and_congr_right; intro bottom
  have := high.2.2.1
  have := bottom.2.2.1
  rw [Nat.mod_add_mod, Nat.mod_eq_of_lt (show h*K+low < P by omega)]

#print axioms Ratio.Encode.verified
end Ratio.Encode
