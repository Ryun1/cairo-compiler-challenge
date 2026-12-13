import Std

namespace Checked.Chunks

structure Bill where
  debit : Nat
  credit : Nat

def run : Nat → List Bill → Option Nat
  | gas, [] => some gas
  | gas, b::bs =>
    if gas < b.debit then none else run (gas-b.debit+b.credit) bs

def needed : List Bill → Nat
  | [] => 0
  | b::bs => b.debit+(needed bs - b.credit)

theorem exact_funding (gas : Nat) (events : List Bill) :
    (run gas events).isSome = true ↔ needed events ≤ gas := by
  induction events generalizing gas with
  | nil => simp [run,needed]
  | cons b bs ih =>
    simp only [run,needed]
    split <;> simp [ih] <;> omega

-- Parameter wide selects the u128 accumulator. Every scalar step costs
-- 1270 net. The final observation of an empty span still requires a debit.
def scalarDebit (wide : Bool) := if wide then 1510 else 1410
def firstCredit (wide : Bool) := if wide then 1040 else 670
def scalar (wide : Bool) : Nat → List Bill
  | 0 => [⟨scalarDebit wide,if wide then 1940 else 1570⟩]
  | n+1 => ⟨scalarDebit wide,if wide then 240 else 140⟩ :: scalar wide n

theorem scalar_cost (wide : Bool) (r : Nat) :
    needed (scalar wide r) = r*1270 + scalarDebit wide := by
  induction r with
  | zero => simp [scalar,needed]
  | succ r ih =>
    rw [scalar,needed,ih,Nat.succ_mul]
    cases wide <;> simp [scalarDebit] <;> omega

def charge (k : Nat) := 1440+200*k

-- The unsuccessful final group attempt earns a credit. It must have
-- been paid in full before that credit is usable.
def groups (wide : Bool) (k r : Nat) : Nat → List Bill
  | 0 => ⟨charge k,200*k⟩ :: scalar wide r
  | q+1 => ⟨charge k,0⟩ :: groups wide k r q

def gate (wide : Bool) : Bill := ⟨3890, firstCredit wide⟩

theorem group_cost (wide : Bool) (k q r : Nat) :
    needed (groups wide k r q) =
      q*charge k + max (charge k) (1440 + r*1270 + scalarDebit wide) := by
  induction q with
  | zero =>
    rw [groups,needed,scalar_cost]
    simp only [charge, Nat.zero_mul, Nat.zero_add]
    omega
  | succ q ih =>
    rw [groups,needed,ih,Nat.succ_mul]
    simp only [Nat.sub_zero]
    omega

-- q full groups then r scalar words following the first checked step.
-- All body operations and the terminal downcast must be on the hot path.
def threshold (wide : Bool) (k q r : Nat) :=
  3890-firstCredit wide + q*charge k + max (charge k) (1440 + r*1270 + scalarDebit wide)

theorem minimum (wide : Bool) (k q r gas : Nat) :
    (run gas (gate wide :: groups wide k r q)).isSome = true ↔
      threshold wide k q r ≤ gas := by
  rw [exact_funding,needed,group_cost]
  unfold threshold gate
  simp only
  have h : firstCredit wide ≤ 1440 := by cases wide <;> decide
  omega

theorem scalar_minimum (wide : Bool) (n gas : Nat) :
    (run gas (gate wide :: scalar wide n)).isSome = true ↔
      3890-firstCredit wide + n*1270 + scalarDebit wide ≤ gas := by
  rw [exact_funding,needed,scalar_cost]
  unfold gate
  cases wide <;> simp [firstCredit,scalarDebit] <;> omega

-- Crossing from 16*q+16 inputs to 16*q+17 can reduce the minimum
-- budget, even though an additional element is read.
theorem cliff (wide : Bool) (q : Nat) :
    threshold wide 16 q 15 = threshold wide 16 (q+1) 0 + (if wide then 12720 else 12620) := by
  induction q with
  | zero => cases wide <;> decide
  | succ n ih =>
    unfold threshold at *
    rw [Nat.succ_mul n (charge 16)] at ih
    rw [Nat.succ_mul (n+1) (charge 16), Nat.succ_mul n (charge 16)]
    omega

-- A failed pop still computes cursor + k in the host address hint.
-- Spare offset space above the end makes that calculation representable.
theorem address (s n i k : Nat) (hi : i ≤ n) (spare : s+n+k < 2^64) :
    s+i+k < 2^64 ∧ (s+i+k ≤ s+n ↔ k ≤ n-i) := by omega

#print axioms address
#print axioms minimum
#print axioms scalar_minimum
#print axioms cliff
end Checked.Chunks
