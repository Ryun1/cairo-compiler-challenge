import Std

namespace Parallel
-- Every opaque atom, including a previously certified exact product, is
-- interpreted as a mathematical integer. An edge supplies *one* environment
-- for all the block arguments simultaneously.
abbrev Env := Nat → Int
abbrev Form := List (Nat × Int)
abbrev Binding := Nat → Form

def eval (v : Env) : Form → Int
  | [] => 0
  | (x,k)::xs => k * v x + eval v xs

def scale (k : Int) (p : Form) : Form := p.map (fun t => (t.1,k*t.2))

def project (edge : Binding) : Form → Form
  | [] => []
  | (x,k)::xs => scale k (edge x) ++ project edge xs

theorem append (v : Env) (p q : Form) :
    eval v (p ++ q) = eval v p + eval v q := by
  induction p with
  | nil => simp [eval]
  | cons t _ ih => rcases t with ⟨x,k⟩; simp [eval, ih, Int.add_assoc]

theorem multiply (v : Env) (p : Form) (k : Int) :
    eval v (scale k p) = k * eval v p := by
  induction p with
  | nil => simp [scale,eval]
  | cons t xs ih =>
    rcases t with ⟨x,a⟩
    change k*a * v x + eval v (scale k xs) = k * (a * v x + eval v xs)
    rw [ih,Int.mul_add,Int.mul_assoc]

theorem translate (before after : Env) (e : Binding)
    (bind : ∀ x, eval before (e x) = after x) (p : Form) :
    eval before (project e p) = eval after p := by
  induction p with
  | nil => rfl
  | cons t _ ih =>
    rcases t with ⟨x,k⟩
    rw [project,append,multiply,bind,ih,eval]

-- The elementary steps of canonicalizing the sparse output.
inductive Equivalent : Form → Form → Prop where
  | same : Equivalent p p
  | skip : Equivalent p q → Equivalent (t::p) (t::q)
  | swap : Equivalent (x::y::p) (y::x::p)
  | merge : Equivalent ((x,a)::(x,b)::p) ((x,a+b)::p)
  | zero : Equivalent ((x,0)::p) p
  | trans : Equivalent p q → Equivalent q r → Equivalent p r
  | reverse : Equivalent p q → Equivalent q p

theorem sound (v : Env) (h : Equivalent p q) : eval v p = eval v q := by
  induction h with
  | same => rfl
  | skip _ ih => simp [eval,ih]
  | swap => simp [eval,Int.add_left_comm]
  | merge => simp [eval,Int.add_mul,Int.add_assoc]
  | zero => simp [eval]
  | trans _ _ a b => exact a.trans b
  | reverse _ a => exact a.symm

inductive Result where
  | ok (n : Int)
  | underflow
  | overflow
deriving DecidableEq

def checked (lo hi n : Int) : Result :=
  if n < lo then .underflow else if hi < n then .overflow else .ok n

-- A different environment and a different permutation may be supplied on
-- each edge. The identity must be established for *every* incoming edge.
theorem replace {ι : Type} (edges : ι → Binding) (goal : Form) (witness : Nat)
    (agree : ∀ i, Equivalent (project (edges i) goal) (edges i witness))
    (i : ι) (before after : Env) (bind : ∀ x, eval before (edges i x) = after x)
    (lo hi : Int) (bounds : lo ≤ after witness ∧ after witness ≤ hi) :
    checked lo hi (eval after goal) = .ok (after witness) := by
  rw [← translate before after _ bind goal, sound before (agree i), bind]
  simp [checked, Int.not_lt.mpr bounds.1, Int.not_lt.mpr bounds.2]

-- No change to prior failures or the sequence of visible effects.
def run (trace : List Nat) (prior : Option Result) (next : Result) :=
  (trace, prior.getD next)

theorem compose (trace : List Nat) (prior : Option Result) (h : a = b) :
    run trace prior a = run trace prior b := by rw [h]

-- Agreement on just one edge is unsound even for unsigned bytes.
example : checked 0 255 (250 + 6) ≠ Result.ok 255 := by decide
#print axioms replace
end Parallel
