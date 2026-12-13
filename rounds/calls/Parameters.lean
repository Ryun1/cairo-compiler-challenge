import Std

namespace Parameters

-- n and m are the original witness and parameter bit widths. A keep slot
-- is opaque and passes through without interpreting its runtime contents.
inductive Slot where
  | keep
  | widen (n m : Nat)

def accepts : Slot → Nat → Prop
  | .keep, _ => True
  | .widen n m, x => n < m ∧ m ≤ 128 ∧ x < 2^n

inductive Fits : List Slot → List Nat → Prop
  | nil : Fits [] []
  | cons : accepts op x → Fits rest xs → Fits (op :: rest) (x :: xs)

def widen (n m x : Nat) : Option Nat :=
  if n < m ∧ m ≤ 128 ∧ x < 2^n then some (x % 2^m) else none

def restore : List Slot → List Nat → Option (List Nat)
  | [], [] => some []
  | .keep :: rest, x :: xs => (restore rest xs).map (x :: ·)
  | .widen n m :: rest, x :: xs => do
    let y ← widen n m x
    return y :: (← restore rest xs)
  | _, _ => none

theorem roundtrip (layout : List Slot) (args : List Nat) (h : Fits layout args) :
    restore layout args = some args := by
  induction h with
  | nil => rfl
  | @cons op x rest xs ok _ ih =>
    cases op with
    | keep => simp [restore,ih]
    | widen n m =>
      change n < m ∧ m ≤ 128 ∧ x < 2^n at ok
      have lt : x < 2^m := Nat.lt_of_lt_of_le ok.2.2
        (Nat.pow_le_pow_right (by decide) (Nat.le_of_lt ok.1))
      simp [restore, widen, ok, Nat.mod_eq_of_lt lt, ih]

-- Effect traces may contain reads and writes. A return or panic includes
-- its entire payload and trace. Timeout is distinct from failure.
inductive Result where
  | returned (values trace : List Nat)
  | panicked (payload trace : List Nat)
  | timeout
  | invalid

-- The recursive call interface is restricted to inputs certified at each
-- call site, which may differ in value but must match the same variant.
abbrev Args (layout : List Slot) := { xs : List Nat // Fits layout xs }
abbrev Call (layout : List Slot) := Args layout → List Nat → Result
abbrev Body (layout : List Slot) := Call layout → List Nat → List Nat → Result

def original (body : Body layout) : Nat → Call layout
  | 0 => fun _ _ => .timeout
  | fuel+1 => fun args state => body (original body fuel) args.val state

def variant (body : Body layout) : Nat → Call layout
  | 0 => fun _ _ => .timeout
  | fuel+1 => fun args state =>
    match restore layout args.val with
    | none => .invalid
    | some ys => body (variant body fuel) ys state

-- The body can make zero or many recursive calls and use their results
-- in later effects. The operator is unconstrained except for its call type.
theorem all_calls (layout : List Slot) (body : Body layout) (fuel : Nat) :
    variant body fuel = original body fuel := by
  induction fuel with
  | zero => rfl
  | succ n ih =>
    funext args state
    simp only [variant, original, ih, roundtrip layout args.val args.property]

-- Check a concrete loop with a wide accumulator. Overflow of the accumulator
-- remains observable, even though a+b and the following conversion always fit.
def wide (a b : Nat) : Nat → Nat → Option Nat
  | 0, s => some s
  | k+1, s => if a+b < 2^64 ∧ a+b < 2^32 ∧ s+(a+b) < 2^64
              then wide a b k (s+(a+b)) else none

def narrow (a b : Nat) : Nat → Nat → Option Nat
  | 0, s => some s
  | k+1, s => if s+(a+b) < 2^64 then narrow a b k (s+(a+b)) else none

theorem accumulator (a : Fin 256) (b : Fin 65536) (n s : Nat) :
    wide a.val b.val n s = narrow a.val b.val n s := by
  induction n generalizing s with
  | zero => rfl
  | succ n ih =>
    have h : a.val + b.val < 2^32 := by omega
    have h' : a.val + b.val < 2^64 := by omega
    simp [wide, narrow, ih, h, h']

#print axioms roundtrip
#print axioms all_calls
#print axioms accumulator
end Parameters
