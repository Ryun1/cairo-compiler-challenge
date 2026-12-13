namespace Checked.Groups
open Checked.Tail

-- The checked recursive path in these images redeposits zero. Credits
-- occur only on terminal exits, so they cannot fund the next header.
def FinalCredit (pay : Tariff E) (price : Nat) : List (List E) → Prop
  | [] => True
  | b::bs => (pay b).debit = price ∧ (bs ≠ [] → (pay b).credit = 0) ∧ FinalCredit pay price bs

theorem chargeCount (pay : Tariff E) (price : Nat) (bs : List (List E))
    (costs : FinalCredit pay price bs) : needed pay bs = bs.length*price := by
  induction bs with
  | nil => simp [needed]
  | cons h t ih =>
    rw [FinalCredit] at costs
    rw [needed, costs.1, ih costs.2.2, List.length_cons, Nat.succ_mul]
    by_cases ht : t = []
    · simp [ht]
    · rw [costs.2.1 ht]
      omega

theorem countExact (hk : 0<k) (p : Packed behavior k s bs r) :
    bs.length = (bs.flatten.length-1)/k + 1 := by
  obtain ⟨pos,lo,hi⟩ := payments p
  have lower : bs.length-1 ≤ (bs.flatten.length-1)/k := by
    rw [Nat.le_div_iff_mul_le hk]
    omega
  have upper : (bs.flatten.length-1)/k < bs.length := by
    rw [Nat.div_lt_iff_lt_mul hk]
    omega
  omega

-- For an arbitrary complete execution, including an early stop. Even
-- though the last body can exit instantly, its entire debit is due.
theorem minimum (hk : 0<k) (p : Packed behavior k s bs r)
    (costs : FinalCredit pay price bs) (gas : Nat) :
    (settle pay gas bs).ok = true ↔ ((bs.flatten.length-1)/k+1)*price ≤ gas := by
  rw [threshold, chargeCount _ _ _ costs, countExact hk p]

-- The shared CASM encoding is the frame-relative variant. Credits are
-- checked separately on each path after the header.
def CheckedHeader (width : Nat) (m : Meter) : Prop :=
  2 ≤ width ∧ 0 < m.cost ∧ m.cost < W ∧ m.pc + 10 ≤ m.fail ∧
    m.words = Checked.Tail.body true width m

instance (width : Nat) (m : Meter) : Decidable (CheckedHeader width m) := by
  unfold CheckedHeader
  infer_instance

def Forced (m : Meter) : Prop :=
  ∀ gas < W, (∃ w, Charge m.cost gas (if m.cost ≤ gas then 1 else 0) w) ∧
    (∀ flag w, Charge m.cost gas flag w →
      (flag = 0 ∧ gas < m.cost ∧ w = gas+(W-m.cost)) ∨
      (flag ≠ 0 ∧ m.cost ≤ gas ∧ w = gas-m.cost))

theorem forced (h : CheckedHeader width m) : Forced m := by
  intro gas hg
  have small := h.2.2.1
  exact ⟨possible _ _ small hg, fun _ _ c => (choices _ _ _ _ small hg).mp c⟩

-- Test both directions of the difference at fixed initial budgets.
-- The smallest charge funds one Single event but no grouped one.
-- The grouped charge buys k events instead of fewer than k on a full
-- continuation. The latter counterexample requires k continuation steps.
theorem crossing (a b : Meter) (k : Nat) (h : a.cost < b.cost ∧ b.cost < k*a.cost)
    (ha : CheckedHeader width a) (hb : CheckedHeader width b) :
    Forced a ∧ Forced b ∧
    (∃ gas < W, a.cost ≤ gas ∧ gas < b.cost) ∧
    (∃ gas < W, b.cost ≤ gas ∧ gas < k*a.cost) := by
  exact ⟨forced ha, forced hb, ⟨a.cost,ha.2.2.1,Nat.le_refl _,h.1⟩,
    ⟨b.cost,hb.2.2.1,Nat.le_refl _,h.2⟩⟩

#print axioms minimum
#print axioms crossing
end Checked.Groups
