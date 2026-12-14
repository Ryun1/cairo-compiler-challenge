-- The arbitrary state may include a trace. Failure of intervening
-- caller work is terminal. Both continuations can inspect that state.
namespace Inline
abbrev Output := Option (Option Nat)
structure Caller (S V : Type) where
  before : Except V S
  zero : S → V
  next : S → Option Nat → V

def observe {S V} (c : Caller S V) (s : S) : Output → V
  | none => c.zero s
  | some value => c.next s value

def original {S V} (c : Caller S V) (x y d : Nat) (bad : V) : V :=
  if x*y < 2^256 then
    match c.before with
    | .error failure => failure
    | .ok s => observe c s (Ratio.source x y d false)
  else bad

def lowered {S V} (c : Caller S V) (plan : Output → Prop) (v : V) : Prop :=
  match c.before with
  | .error failure => v=failure
  | .ok s => ∃ out, plan out ∧ v=observe c s out

theorem preserves {S V} (c : Caller S V) (v bad : V) (x y d : Nat)
    (hx : x < 2^128) (hy : y < 2^128) (plan : Output → Prop)
    (check : ∀ o, plan o ↔ o=Ratio.source x y d false) :
    lowered c plan v ↔ v=original c x y d bad := by
  have full := Nat.mul_le_mul (show x≤2^128-1 by omega) (show y≤2^128-1 by omega)
  have bound : x*y < 2^256 := by omega
  unfold lowered original
  rw [ite_eq_left bound]
  cases c.before <;> simp [check]

theorem runtime {S V} (c : Caller S V) (v bad : V) (x y d cap : Nat)
    (root : Bool) (hx : x < 2^128) (hy : y < 2^64) (hd : d < 2^128)
    (valid : 2^64 ≤ d → Weighted.cap_valid (x*y) d cap root) :
    lowered c (Weighted.runtime x y d cap root) v ↔ v=original c x y d bad :=
  preserves c v bad x y d hx (by omega) _ (Weighted.exact _ _ _ _ _ hx hy hd valid)

def fixed (x y d : Nat) : Output → Prop
  | none => False
  | some out => Ratio.two (Ratio.numerator x y d false) d out

def single (x y d : Nat) : Output → Prop
  | some (some q) => ∃ r, Ratio.constraints (Ratio.numerator x y d false) d q r
  | _ => False

theorem fixed_exact (x y d : Nat) (ok : Ratio.Inputs x y d) (out : Output) :
    fixed x y d out ↔ out=Ratio.source x y d false := by
  cases out with
  | none => simp [fixed,(Ratio.specification ok false).2]
  | some value => exact (Ratio.fused ok false value).trans eq_comm

theorem single_exact (x y d : Nat) (ok : Ratio.Inputs x y d)
    (fits : Ratio.numerator x y d false / d < 2^128) (out : Output) :
    single x y d out ↔ out=Ratio.source x y d false := by
  cases out with
  | none => simp [single,(Ratio.specification ok false).2]
  | some value =>
    cases value with
    | none => simp [single,(Ratio.specification ok false).2,fits]
    | some q => exact (Ratio.single ok false q fits).trans eq_comm

#print axioms Inline.preserves
#print axioms Inline.runtime
#print axioms Inline.fixed_exact
#print axioms Inline.single_exact
end Inline
