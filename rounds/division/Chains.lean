namespace Checked.DivMod

-- full = true keeps both raw bounds at this step. Otherwise the
-- successor constrains either q or r, selected by the direction bit.
-- An empty suffix checks the last selected limb against W. Thus a
-- nonempty n-step chain uses 2*n + 1 checks when sharing is enabled.
structure Stage where
  d : Nat
  feedQ : Bool
  q : Nat
  r : Nat
  shifted : Nat
  prod : Nat

def Stage.next (s : Stage) := if s.feedQ then s.q else s.r

def Stage.test (s : Stage) (full : Bool) (x : Nat) : Prop :=
  (if s.feedQ then s.r < W else s.q < W) ∧
  (full = true → s.next < W) ∧
  s.shifted = (s.r + (W-s.d))%prime ∧ s.shifted < W ∧
  s.prod = (s.q*s.d)%prime ∧ x = (s.prod+s.r)%prime

def chain (full : Bool) (x : Nat) : List Stage → Prop
  | [] => x < W
  | s::ss => s.test full x ∧ chain full s.next ss

def cap : List Nat → Nat
  | [] => W
  | d::ds => cap ds * d

def safe : List Nat → Bool
  | [] => true
  | d::ds => decide (0 < d ∧ d ≤ W ∧ W ≤ cap ds ∧ cap ds + W < prime ∧
                       cap ds * d < prime) && safe ds

theorem full_step (s : Stage) (x : Nat) :
    s.test true x ↔ constraints x s.d s.q s.r s.shifted s.prod := by
  unfold Stage.test Stage.next constraints
  cases s.feedQ <;> simp [and_assoc, and_left_comm, and_comm]

-- The backward argument bounds the dividend of each division *before*
-- assuming that it belongs to the Sierra input interval. Otherwise the
-- argument would be circular for intermediate witnesses.
theorem backward (ss : List Stage) (x : Nat) (ok : safe (ss.map Stage.d))
    (accept : chain false x ss) :
    x < cap (ss.map Stage.d) ∧ (x < W → chain true x ss) := by
  induction ss generalizing x with
  | nil => exact ⟨accept,fun h => h⟩
  | cons s ss ih =>
    simp only [List.map_cons,safe,Bool.and_eq_true,decide_eq_true_eq] at ok
    obtain ⟨⟨hd,hs,base,shiftBound,total⟩,tail⟩ := ok
    rw [chain] at accept
    obtain ⟨⟨other,_,es,small,ep,ex⟩,rest⟩ := accept
    obtain ⟨hn,continueProof⟩ := ih s.next tail rest
    have limbs : s.q < cap (ss.map Stage.d) ∧ s.r < cap (ss.map Stage.d) := by
      unfold Stage.next at hn
      cases e : s.feedQ <;> simp [e] at hn other <;> omega
    have noWrap : s.r + (W-s.d) < prime := by omega
    have bounded : s.r < s.d := by
      rw [Nat.mod_eq_of_lt noWrap] at es
      omega
    have below : s.q*s.d+s.r < cap (ss.map Stage.d)*s.d := by
      have h := Nat.mul_le_mul_right s.d (Nat.succ_le_of_lt limbs.1)
      rw [Nat.succ_mul] at h
      omega
    have ep' := ep
    have ex' := ex
    rw [Nat.mod_eq_of_lt (by omega)] at ep'
    rw [ep',Nat.mod_eq_of_lt (by omega)] at ex'
    refine ⟨?_,?_⟩
    · rw [List.map_cons,cap,ex']
      exact below
    intro hx
    have hq := Nat.mul_le_mul_left s.q hd
    rw [Nat.mul_one] at hq
    have next : s.next < W := by
      unfold Stage.next
      split <;> omega
    exact ⟨⟨other,fun _ => next,es,small,ep,ex⟩,continueProof next⟩

theorem equivalent (ss : List Stage) (x : Nat)
    (ok : safe (ss.map Stage.d)) (hx : x < W) :
    chain false x ss ↔ chain true x ss := by
  refine ⟨fun h => (backward ss x ok h).2 hx,?_⟩
  clear ok hx
  induction ss generalizing x with
  | nil => exact id
  | cons s ss ih =>
    rintro ⟨⟨a,_,b⟩,rest⟩
    exact ⟨⟨a,by simp,b⟩,ih _ rest⟩

#print axioms full_step
#print axioms equivalent
end Checked.DivMod

namespace Checked.DivMod
open Translation

-- A join is not implied by consecutive Sierra IDs. The extractor rejects
-- intervening branch targets and nontrivial instructions. Here we check
-- the physical dependency, PC, pointer and interval compatibility.
def linked (a b : Site) (feedQ : Bool) : Bool :=
  let limb := if feedQ then a.info.quotient else a.info.remainder
  decide (b.pc = a.pc + a.words.length ∧ b.ptr = a.outputPtr ∧ b.idx = a.outputIdx ∧
          b.x = (if feedQ then a.q else a.r) ∧
          b.info.input.lo ≤ limb.lo ∧ limb.hi ≤ b.info.input.hi)

theorem transport (a b : Site) (feedQ : Bool) (h : linked a b feedQ)
    (m : Mem) (hx : inRange ((if feedQ then a.q else a.r).read m a.delta)
           (if feedQ then a.info.quotient else a.info.remainder)) :
    inRange (b.x.read m a.delta) b.info.input ∧
    b.ptr.read m a.delta = a.outputPtr.read m a.delta ∧ b.idx = a.outputIdx := by
  simp only [linked,decide_eq_true_eq] at h
  obtain ⟨_,e,idx,hx',a1,a2⟩ := h
  rw [hx',e]
  exact ⟨⟨Nat.le_trans a1 hx.1,Nat.le_trans hx.2 a2⟩,rfl,idx⟩

-- A scalar reference count, independent of how the backend prices it.
def checks (full : Bool) : List Stage → Nat
  | [] => if full then 0 else 1
  | _::ss => (if full then 3 else 2) + checks full ss

theorem cost (ss : List Stage) :
    checks true ss = 3*ss.length ∧ checks false ss = 2*ss.length+1 := by
  induction ss with
  | nil => decide +kernel
  | cons head tail ih =>
    simp only [checks, List.length_cons, Bool.false_eq_true, ↓reduceIte]
    omega

#print axioms transport
#print axioms cost
end Checked.DivMod
