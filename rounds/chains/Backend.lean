namespace Checked.DivMod
open Translation

-- Rust's checked product cap is a sufficient test for every suffix,
-- including the shifted remainder's no-wrap obligation.
theorem product_safe (ds : List Nat) (positive : 0 < ds.prod)
    (limit : ds.prod ≤ 2^122) :
    cap ds = W * ds.prod ∧ safe ds = true := by
  induction ds with
  | nil => simp [cap,safe]
  | cons d ds ih =>
    rw [List.prod_cons] at positive limit
    have hd : 0 < d := Nat.pos_of_mul_pos_right positive
    have hp : 0 < ds.prod := Nat.pos_of_mul_pos_left positive
    have small := Nat.le_trans (Nat.le_mul_of_pos_left ds.prod hd) limit
    have sd := Nat.le_trans (Nat.le_mul_of_pos_right d hp) limit
    obtain ⟨hcap,hs⟩ := ih hp small
    have eq : cap ds * d = W * (d * ds.prod) := by
      rw [hcap,Nat.mul_assoc,Nat.mul_comm ds.prod]
    refine ⟨by rw [cap,List.prod_cons,eq],?_⟩
    have low := Nat.le_mul_of_pos_right W hp
    have high := Nat.mul_le_mul_left W small
    have total := Nat.mul_le_mul_left W limit
    rw [safe,Bool.and_eq_true,decide_eq_true_eq,eq,hcap]
    have size : 2^122 ≤ W := by decide
    have gap : W * 2^122 + W < prime := by decide
    exact ⟨⟨hd,Nat.le_trans sd size,low,by omega,by omega⟩,hs⟩

def Site.sharedValid (s : Site) (feedQ : Bool) : Bool :=
  s.info.valid && decide (
    (s.x.fp = true ∨ s.x.off < 0) ∧ (s.ptr.fp = true ∨ s.ptr.off < 0) ∧
    s.outputPtr = s.ptr.move 4 ∧ s.outputIdx = s.idx+2 ∧
    s.q = ap (-4) ∧ s.r = ap (-3) ∧ s.delta = 4 ∧
    s.hint = ⟨s.pc,s.x,s.info.d,ap 0,ap 1⟩ ∧
    parseShort feedQ s.words = some (shortTemplate feedQ s.x s.ptr s.idx s.info.d))

-- Any values in the four cells are allowed. A shortened site alone is
-- insufficient. The following suffix must actually constrain its selected
-- output, and its input must agree with the selected cell.
theorem shared_suffix (s : Site) (feedQ : Bool) (ok : s.sharedValid feedQ)
    (m : Mem) (tail : List Stage) (hx : inRange (s.x.read m 0) s.info.input)
    (limit : safe (s.info.d :: tail.map Stage.d)) :
    let head := stage feedQ s.info.d m
    s.outputPtr.read m s.delta = s.ptr.read m 0 ∧ s.outputIdx = s.idx+2 ∧
    (if feedQ then s.q else s.r).read m s.delta = head.next ∧
    ∃ code, parseShort feedQ s.words = some code ∧
      (code.holds feedQ m ∧ chain false head.next tail ↔
       chain true (s.x.read m 0) (head :: tail)) := by
  simp only [Site.sharedValid,Bool.and_eq_true,decide_eq_true_eq] at ok
  obtain ⟨ht,_,_,hp,hi,hq,hr,ha,_,hc⟩ := ok
  simp only [Info.valid,decide_eq_true_eq] at ht
  dsimp only
  rw [hp,ha,Ref.stable,hq,hr]
  refine ⟨rfl,hi,by cases feedQ <;> rfl,_,hc,?_⟩
  rw [short_ok]
  exact equivalent (stage feedQ s.info.d m :: tail) (s.x.read m 0) limit (Nat.lt_of_le_of_lt hx.2 ht.2.1)

#print axioms product_safe
#print axioms shared_suffix
end Checked.DivMod
