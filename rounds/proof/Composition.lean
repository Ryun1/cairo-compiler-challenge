-- Append after Arithmetic.lean and Product.lean. The region is pure. Leaves
-- stand for runtime SSA values. No assumptions are made about their producer
-- beyond its range. The branch flag models an already evaluated condition.
namespace Checked.Region

inductive Expr where
  | leaf (x : Nat)
  | binary (op : Op) (limit : Nat) (left right : Expr)
  | product (limit : Nat) (left right : Expr)
  | cast (limit : Nat) (arg : Expr)
  | branch (flag : Bool) (yes no : Expr)

def narrow (limit x : Nat) : Option Nat := if x ≤ limit then some x else none

def eval : Expr → Option Nat
  | .leaf x => some x
  | .binary op limit a b => do source op limit (← eval a) (← eval b)
  | .product limit a b => do narrow limit ((← eval a) * (← eval b))
  | .cast limit a => do narrow limit (← eval a)
  | .branch flag a b => if flag then eval a else eval b

def field : Expr → Nat
  | .leaf x => x
  | .binary .add _ a b => (field a + field b) % prime
  | .binary .sub _ a b => (field a + prime - field b) % prime
  | .product _ a b => (field a * field b) % prime
  | .cast _ a => field a
  | .branch flag a b => if flag then field a else field b

inductive Certificate : Expr → Bounds → Prop where
  | leaf {x a} : inRange x a → a.hi < 2^128 → Certificate (.leaf x) a
  | binary {op limit l r a b out} :
      Certificate l a → Certificate r b → valid op a b out limit →
      limit < 2^128 → Certificate (.binary op limit l r) out
  | product {limit l r a b out} :
      Certificate l a → Certificate r b →
      exactProduct a.lo b.lo out.lo → exactProduct a.hi b.hi out.hi →
      out.hi ≤ limit → limit < 2^128 → Certificate (.product limit l r) out
  | cast {limit e a} :
      Certificate e a → a.hi ≤ limit → Certificate (.cast limit e) a
  | branch {flag l r a b} :
      Certificate l a → Certificate r b →
      Certificate (.branch flag l r) ⟨min a.lo b.lo, max a.hi b.hi⟩

theorem certified {e : Expr} {out : Bounds} (h : Certificate e out) :
    eval e = some (field e) ∧ inRange (field e) out ∧ out.hi < 2^128 := by
  have hp : 2^129 < prime := by decide
  induction h with
  | leaf hx hlim => exact ⟨rfl,hx,hlim⟩
  | @binary op limit l r a b out _ _ v small il ir =>
    obtain ⟨hl,hx,ha⟩ := il
    obtain ⟨hr,hy,hb⟩ := ir
    have upper := v.2.2.2.1
    have hxl := hx.2
    have hyl := hy.2
    have ok : accepts op (field l) (field r) (field (.binary op limit l r)) := by
      cases op with
      | add => exact ⟨Nat.mod_lt _ (by omega : 0 < prime),rfl⟩
      | sub => exact (sub_semantics _ _ _ (by omega) (by omega)).mpr rfl
    obtain ⟨eq,bound⟩ := (sound_complete _ _ _ _ _ _ _ _ v hx hy small).mp ok
    exact ⟨by simp only [eval,hl,hr,Option.bind_eq_bind,Option.bind_some,eq],bound,by omega⟩
  | product _ _ lo hi fits small il ir =>
    obtain ⟨hl,hx,_⟩ := il
    obtain ⟨hr,hy,_⟩ := ir
    obtain ⟨eq,bound⟩ := product_correct _ _ _ _ _ _ hx hy lo hi fits small
    exact ⟨by simp only [eval,hl,hr,Option.bind_eq_bind,Option.bind_some,narrow,field,eq],bound,by omega⟩
  | cast _ le ih =>
    obtain ⟨he,hx,small⟩ := ih
    exact ⟨by simp [eval,he,field,narrow,Nat.le_trans hx.2 le],hx,small⟩
  | @branch flag l r a b _ _ il ir =>
    obtain ⟨hl,hx,ha⟩ := il
    obtain ⟨hr,hy,hb⟩ := ir
    unfold inRange at hx hy
    cases flag <;> simp [eval,field,hl,hr,inRange] <;> omega

#print axioms certified
end Checked.Region
