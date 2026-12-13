import Std
namespace Tariff

structure Delivery where
  zone : Fin 256
  fallback : Fin 65536
  surcharge : Fin 65536

def rates : List (Fin 65536) := [90,125,180,240,310,350,415,490,530,615,760,890]

def price (d : Delivery) : Nat :=
  (rates[d.zone.val]?.getD d.fallback).val + d.surcharge.val

-- The source checks addition in u64, conversion to u32, and the final
-- u64 accumulation. The transformed program keeps the last check.
def charge (base : Nat) (d : Delivery) : Option Nat :=
  if price d < 2^64 ∧ price d < 2^32 ∧ base + price d < 2^64
  then some (base + price d) else none

def chargeNarrow (base : Nat) (d : Delivery) : Option Nat :=
  if base + price d < 2^64 then some (base + price d) else none

theorem bounded (d : Delivery) : price d ≤ 131070 := by
  unfold price
  omega

theorem same_charge (base : Nat) (d : Delivery) : charge base d = chargeNarrow base d := by
  have h := bounded d
  unfold charge chargeNarrow
  split <;> split <;> first | rfl | omega

-- Only one final write on success. Failure never writes a partial balance.
def batch (step : Nat → Delivery → Option Nat) (base : Nat) (ds : List Delivery) :
    Option Nat × List Nat :=
  match ds.foldlM step base with
  | some v => (some v, [v])
  | none => (none, [])

theorem same_storage (base : Nat) (ds : List Delivery) :
    batch charge base ds = batch chargeNarrow base ds := by
  have h : charge = chargeNarrow := by funext b d; exact same_charge b d
  rw [h]

example : chargeNarrow (2^64-1) ⟨0,0,0⟩ = none := by decide +kernel
#print axioms bounded
#print axioms same_charge
#print axioms same_storage
end Tariff
