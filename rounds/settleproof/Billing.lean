import Terms

namespace Settle
local notation "P" => (2^251 + 17*2^192 + 1 : Nat)
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)

-- A specification over natural numbers, independent of the target
-- field, division algorithms, limb borrowing and stack layout.
def pay (s : State) (g c discount used : Nat) : StepResult :=
  if c<discount then ⟨.fail g netUnderflow,used+1⟩ else
  let net := c-discount
  if s.balance<net then ⟨.fail g balanceUnderflow,used+2⟩ else
  let remaining := s.balance-net
  let refund := if s.low<net then 0 else 300
  ⟨.more ⟨g+refund,remaining%R,remaining/R⟩,used+2⟩

def applyDiscount (s : State) (g c rate used : Nat) : StepResult :=
  let discount := c*rate/10000
  if discount<R then pay s g c discount (used+7)
  else ⟨.fail g discountOverflow,used+4⟩

def invoice (s : State) (x : Line) (g : Nat) : StepResult :=
  if x.total=0 then ⟨.fail g divisionByZero,1⟩ else
  let c := x.amount*x.units/x.total
  if c<R then
    let refund := if x.total<K then 0 else 940
    let checks := if x.total<K then 9 else 6
    applyDiscount s (g+refund) c x.bps checks
  else ⟨.fail g chargeOverflow,11⟩

def source (i : Input) : StepResult :=
  let s := i.account
  if s.gas<8360 then ⟨.fail s.gas outOfGas,1⟩ else
  if i.words=0 then ⟨.stop { s with gas := s.gas+700 },1⟩ else
  invoice s i.row (s.gas-8360)

-- Branch rules for arbitrary comparison witnesses and for the
-- compiler-prescribed comparison result. An impossible branch must
-- be excluded separately by a machine constraint in either mode.
theorem takeZero (mode : Bool) {cond zero nz : Prop} (test : ¬cond) (bad : ¬nz) :
    Weight.select mode cond zero nz ↔ zero := by simp [Weight.select,test,bad]

theorem takeNonzero (mode : Bool) {cond zero nz : Prop} (test : cond) (bad : ¬zero) :
    Weight.select mode cond zero nz ↔ nz := by simp [Weight.select,test,bad]

theorem rejects {v : Nat} {tail : Prop} (h : R≤v) : ¬(v<R ∧ tail) :=
  fun x => (Nat.not_lt_of_le h) x.1

theorem fitting {x y : Nat} (hx : x<R) (ok : y≤x) :
    sub x y = x-y ∧ sub x y<R ∧ R≤(sub x y+R)%P := by
  have val : sub x y = x-y := by
    unfold sub
    rw [Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
    omega
  rw [val,Nat.mod_eq_of_lt (by omega)]
  omega

theorem borrow {x y : Nat} (hy : y<R) (small : x<y) :
    R≤sub x y ∧ (sub x y+R)%P<R ∧ (sub x y+R)%P=x+R-y := by
  unfold sub
  rw [Nat.mod_eq_of_lt (by omega : x+P-y<P),
      Nat.mod_eq_sub_mod (by omega),Nat.mod_eq_of_lt (by omega)]
  omega

theorem cut (x y : Nat) (hx : x<R) (hy : y<R) :
    (x+(R-y))%P<R ↔ x<y := by
  rw [Nat.mod_eq_of_lt (by omega)]
  omega

theorem negativeShift (x y : Nat) (hy : y<R) :
    (x+(P-y))%P = sub x y := by unfold sub; rw [show x+(P-y)=x+P-y by omega]

theorem debit_low (s : State) (c discount : Nat) (ok : discount≤c)
    (hs : s.valid) (available : c-discount≤s.low) (g used : Nat) :
    pay s g c discount used =
      ⟨.more ⟨g+300,s.low-(c-discount),s.high⟩,used+2⟩ := by
  have funds : c-discount≤s.balance := Nat.le_trans available (Nat.le_add_left _ _)
  have lo := hs.2.1
  simp only [pay,ite_eq_right (Nat.not_lt_of_le ok),ite_eq_right (Nat.not_lt_of_le funds),
             ite_eq_right (Nat.not_lt_of_le available)]
  unfold State.balance
  congr 3 <;> omega

theorem debit_high (s : State) (c discount : Nat) (ok : discount≤c) (hc : c<R)
    (need : s.low<c-discount) (g used : Nat) :
    pay s g c discount used =
      if s.high=0 then ⟨.fail g balanceUnderflow,used+2⟩
      else ⟨.more ⟨g,s.low+R-(c-discount),s.high-1⟩,used+2⟩ := by
  simp only [pay,ite_eq_right (Nat.not_lt_of_le ok),ite_eq_left need,State.balance]
  by_cases emptyHigh : s.high=0
  · simp [emptyHigh,need]
  · rw [ite_eq_right emptyHigh,ite_eq_right (by omega : ¬s.high*R+s.low<c-discount)]
    congr 3 <;> omega

end Settle
