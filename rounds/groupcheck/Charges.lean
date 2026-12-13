namespace Checked.Groups

structure Bill where
  debit : Nat
  credit : Nat

structure View (E : Type) where
  ok : Bool
  gas : Nat
  events : List E

-- Each debit is required before entering the corresponding group.
-- A credit on its path becomes usable only after that debit succeeds.
abbrev Tariff (E : Type) := List E → Bill

def needed (pay : Tariff E) : List (List E) → Nat
  | [] => 0
  | h::t => (pay h).debit + (needed pay t - (pay h).credit)

def settle (pay : Tariff E) (gas : Nat) : List (List E) → View E
  | [] => ⟨true,gas,[]⟩
  | h::t =>
    let bill := pay h
    if gas < bill.debit then ⟨false,gas,[]⟩
    else
      let out := settle pay (gas-bill.debit+bill.credit) t
      { out with events := h++out.events }

theorem threshold (pay : Tariff E) (gas : Nat) (blocks : List (List E)) :
    (settle pay gas blocks).ok = true ↔ needed pay blocks ≤ gas := by
  induction blocks generalizing gas with
  | nil => simp [settle,needed]
  | cons h t ih =>
    simp only [settle,needed]
    split <;> simp [ih] <;> omega

theorem funded (pay : Tariff E) (gas : Nat) (blocks : List (List E))
    (enough : needed pay blocks ≤ gas) :
    (settle pay gas blocks).events = blocks.flatten := by
  induction blocks generalizing gas with
  | nil => rfl
  | cons h t ih =>
    rw [needed] at enough
    simp only [settle,List.flatten_cons]
    rw [ite_eq_right (by omega : ¬gas < (pay h).debit)]
    simp only
    rw [ih _ (by omega)]

-- When gas is too low, only the events of a complete prefix occur.
-- In particular no prefix of a rejected group is observed.
theorem stopped (pay : Tariff E) (gas : Nat) (blocks : List (List E))
    (short : gas < needed pay blocks) :
    ∃ paid next rest, blocks=paid++next::rest ∧
      (settle pay gas blocks).events=paid.flatten ∧
      (settle pay gas blocks).gas < (pay next).debit := by
  induction blocks generalizing gas with
  | nil => simp [needed] at short
  | cons h t ih =>
    by_cases fail : gas < (pay h).debit
    · exact ⟨[],h,t,rfl,by simp [settle,fail],by simp [settle,fail]⟩
    · rw [needed] at short
      have next : gas-(pay h).debit+(pay h).credit < needed pay t := by omega
      obtain ⟨paid,n,rest,shape,events,cost⟩ := ih _ next
      refine ⟨h::paid,n,rest,by simp [shape],?_,?_⟩
      · simp [settle,fail,events]
      · simpa [settle,fail] using cost

-- For a fixed event trace and per-group schedules the least budget
-- that permits both executions is exactly the larger of the two
-- backwards requirements. No monotonicity across policies is needed.
theorem joint (a b : Tariff E) (x y : List (List E)) (same : x.flatten=y.flatten)
    (gas : Nat) :
    ((settle a gas x).ok=true ∧ (settle b gas y).ok=true ∧
       (settle a gas x).events=(settle b gas y).events) ↔
      max (needed a x) (needed b y) ≤ gas := by
  rw [threshold,threshold]
  constructor
  · rintro ⟨_,_,_⟩
    omega
  · intro h
    refine ⟨by omega,by omega,?_⟩
    rw [funded a _ _ (by omega),funded b _ _ (by omega),same]

theorem grouped (body : Body S E R) (s : S) (events : List E) (r : R)
    (run : Run body s events r) (k : Nat) (hk : 0<k) (a b : Tariff E) :
    ∃ x y, Packed body 1 s x r ∧ Packed body k s y r ∧
      x.flatten=events ∧ y.flatten=events ∧
      (∀ gas, ((settle a gas x).ok=true ∧ (settle b gas y).ok=true ∧
          (settle a gas x).events=(settle b gas y).events) ↔
        max (needed a x) (needed b y) ≤ gas) := by
  obtain ⟨x,hx,fx⟩ := (equivalent (by decide : 0<1) _ _ _ _).mp run
  obtain ⟨y,hy,fy⟩ := (equivalent hk _ _ _ _).mp run
  exact ⟨x,y,hx,hy,fx,fy,joint _ _ _ _ (fx.trans fy.symm)⟩

#print axioms threshold
#print axioms stopped
#print axioms grouped
end Checked.Groups
