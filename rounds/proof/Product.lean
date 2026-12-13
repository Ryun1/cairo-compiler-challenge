-- Appended to Arithmetic.lean by product.py.
namespace Checked

def exactProduct (x y z : Nat) : Prop :=
  if x = 0 then z = 0 else z / x = y ∧ z % x = 0

theorem exact_iff (x y z : Nat) : exactProduct x y z ↔ z = x*y := by
  unfold exactProduct
  by_cases h : x = 0
  · simp [h]
  rw [ite_eq_right h]
  constructor
  · rintro ⟨hd,hm⟩
    have eq := Nat.mod_add_div z x
    rwa [hd, hm, Nat.zero_add, eq_comm] at eq
  · rintro rfl
    simp [Nat.mul_div_cancel_left _ (by omega : x > 0)]

theorem product_correct (a b out : Bounds) (x y limit : Nat)
    (hx : inRange x a) (hy : inRange y b)
    (lo : exactProduct a.lo b.lo out.lo)
    (hi : exactProduct a.hi b.hi out.hi)
    (fits : out.hi ≤ limit) (small : limit < 2^128) :
    (if x*y ≤ limit then some (x*y) else none) = some ((x*y)%prime) ∧
    inRange ((x*y)%prime) out := by
  have hp : 2^129 < prime := by decide
  have low := Nat.mul_le_mul hx.1 hy.1
  have high := Nat.mul_le_mul hx.2 hy.2
  rw [← (exact_iff _ _ _).mp lo] at low
  rw [← (exact_iff _ _ _).mp hi] at high
  rw [Nat.mod_eq_of_lt (by omega : x*y < prime), ite_eq_left (by omega : x*y ≤ limit)]
  exact ⟨rfl, low, high⟩

-- The first instruction pushes a product. Use the same stack semantics for
-- the remaining instructions, including the success tag and returned cell.
def mulFirst (args : List Nat) (a : Arg) (m : Nat) (tail : List Instr) : Option (List Nat) := do
  run args [((← a.read args []) * m) % prime] tail

def packTail : List Instr :=
  [.add (.ap 0) (.fp 0), .copy (.imm 0), .copy (.imm 0), .copy (.ap 2), .ret]

def renderedPack (m : Nat) :=
  ("[ap + 0] = [fp + -4] * " ++ toString m ++ ", ap++;") :: packTail.map Instr.render

theorem pack (x y : Fin 256) :
    mulFirst [y.val,x.val] (.fp 1) 256 packTail = some [x.val * 256 + y.val, 0, 0] ∧
    x.val * 256 + y.val < 2^16 := by
  have hp : 2^129 < prime := by decide
  simp only [mulFirst, packTail, run, Arg.read, List.getElem?_cons_zero, List.getElem?_cons_succ,
    Option.bind_eq_bind, Option.bind_some, List.take, Option.some.injEq, List.cons.injEq, and_true]
  rw [Nat.mod_eq_of_lt (by omega : x.val * 256 < prime)]
  rw [Nat.mod_eq_of_lt (by omega : x.val * 256 + y.val < prime)]
  omega

#print axioms exact_iff
#print axioms product_correct
#print axioms pack
end Checked
