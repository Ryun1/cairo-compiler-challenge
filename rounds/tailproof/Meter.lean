namespace Checked.Tail

abbrev W : Nat := 2^128
abbrev P : Nat := 2^251 + 17*2^192 + 1

-- A withdrawal hint is a field element. Either branch must prove its
-- choice with a single canonical RC witness. Zero jumps to the failure
-- block after checking gas + W - cost, nonzero checks gas - cost.
def Charge (cost gas flag witness : Nat) : Prop :=
  witness < W ∧ (if flag = 0 then witness = (gas + (W-cost))%P
    else gas = (witness+cost)%P)

theorem choices (cost gas flag witness : Nat) (hc : cost < W) (hg : gas < W) :
    Charge cost gas flag witness ↔
    (flag = 0 ∧ gas < cost ∧ witness = gas + (W-cost)) ∨
    (flag ≠ 0 ∧ cost ≤ gas ∧ witness = gas-cost) := by
  have big : 2*W < P := by decide
  by_cases h : flag = 0
  · simp [Charge,h,Nat.mod_eq_of_lt (by omega : gas+(W-cost) < P)]
    omega
  · simp only [Charge,h,↓reduceIte,false_and,false_or,ne_eq,not_false_eq_true,true_and]
    constructor
    · rintro ⟨hw,eq⟩
      rw [Nat.mod_eq_of_lt (by omega)] at eq
      omega
    · rintro ⟨hle,rfl⟩
      rw [Nat.mod_eq_of_lt (by omega : gas-cost+cost < P)]
      omega

theorem possible (cost gas : Nat) (hc : cost < W) (hg : gas < W) :
    ∃ w, Charge cost gas (if cost ≤ gas then 1 else 0) w := by
  by_cases h : cost ≤ gas
  · exact ⟨gas-cost, (choices _ _ _ _ hc hg).mpr (.inr ⟨by simp [h],h,rfl⟩)⟩
  · exact ⟨gas+(W-cost), (choices _ _ _ _ hc hg).mpr (.inl ⟨by simp [h],by omega,rfl⟩)⟩

structure Meter where
  pc : Nat
  fail : Nat
  cost : Nat
  refund : Nat
  words : List Int

-- In the first copy the inputs are frame relative. In the second
-- they start at AP-width. AP advances after the jump and the assertion.
def body (frame : Bool) (width : Nat) (m : Meter) : List Int :=
  let rc := -((width : Int)+2)
  let g := rc + (if frame then 1 else 2)
  let check := instruction (if frame then 16386 else 16384) (-1) rc 0
  [instruction 2566 0 (-1) 1, 7,
   instruction (if frame then 18470 else 18468) 0 g 1, ((W : Int) - m.cost),check,
   instruction 263 (-1) (-1) 1,(m.fail : Int) - m.pc - 5,
   instruction (if frame then 18469 else 18468) g 0 1, (m.cost : Int),check]

def Meter.valid (m : Meter) (frame : Bool) (width : Nat) : Bool :=
  decide (0 < m.cost ∧ m.cost < W ∧ m.cost+700 = m.refund ∧
          m.pc+10 ≤ m.fail ∧ m.words = body frame width m)

structure Prices where
  old : Meter
  first : Meter
  later : Meter

def validPrices (p : Plan) (e : Encoded) (t : Prices) : Bool :=
  let w := (p.moves.map Move.width).sum
  decide (2 ≤ w ∧ t.old.pc = e.srcEntry ∧ t.first.pc = e.entry ∧ t.later.pc = e.header ∧
    t.old.valid true w = true ∧ t.first.valid true w = true ∧ t.later.valid false w = true ∧
    t.first.cost+200 = t.old.cost ∧ t.later.cost+100 = t.old.cost)

-- n is the number of successful transfers before the final normal
-- exit. Each such execution withdraws n+1 times, with no redeposit
-- until exit. Compare ordinary integer budgets before any field wrap.
def budget (t : Prices) (n : Nat) :=
  (t.old.cost + n*t.old.cost, t.first.cost + n*t.later.cost)

def saved (n : Nat) := if n = 0 then 0 else 100*(n+1)

def PricingFacts (t : Prices) : Prop :=
  (∀ n gas, (budget t n).1 ≤ gas →
     (budget t n).2 ≤ gas ∧
     (gas - (budget t n).2 + (if n = 0 then t.first.refund else t.later.refund)) =
       gas - (budget t n).1 + t.old.refund + saved n) ∧
  (∃ gas, gas < W ∧ gas < t.old.cost ∧ t.first.cost ≤ gas) ∧
  ∀ m ∈ [t.old,t.first,t.later], ∀ gas, gas < W →
    (∃ w, Charge m.cost gas (if m.cost ≤ gas then 1 else 0) w) ∧
    (∀ flag w, Charge m.cost gas flag w → (flag = 0 ↔ gas < m.cost))

theorem pricing (p : Plan) (e : Encoded) (t : Prices) (h : validPrices p e t) :
    PricingFacts t := by
  simp only [validPrices,Meter.valid,decide_eq_true_eq] at h
  obtain ⟨_,_,_,_,⟨_,old,r,_,_⟩,⟨_,first,r₁,_,_⟩,⟨_,later,r₂,_,_⟩,h₁,h₂⟩ := h
  refine ⟨?_,⟨t.first.cost,first,by omega,Nat.le_refl _⟩,?_⟩
  · intro n gas
    have extra : n * t.old.cost = n * t.later.cost + n*100 := by
      rw [← h₂,Nat.mul_add]
    simp only [budget,saved]
    split <;> omega
  · intro m hm gas hg
    have hc : m.cost < W := by
      simp only [List.mem_cons,List.not_mem_nil,or_false] at hm
      rcases hm with rfl|rfl|rfl <;> assumption
    refine ⟨possible _ _ hc hg,?_⟩
    intro flag w hw
    rw [choices _ _ _ _ hc hg] at hw
    omega

#print axioms pricing
end Checked.Tail
