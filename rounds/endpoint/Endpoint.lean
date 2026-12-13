import Std

namespace Exclude

inductive Op where | add | sub

def applyOp (op : Op) (x y : Int) := match op with
  | .add => x + y
  | .sub => x - y

def lo (op : Op) (a c d : Int) := applyOp op a (match op with
  | .add => c
  | .sub => d)

def hi (op : Op) (b c d : Int) := applyOp op b (match op with
  | .add => d
  | .sub => c)

theorem rectangle {a b c d x y : Int} (op : Op)
    (hx : a ≤ x ∧ x ≤ b) (hy : c ≤ y ∧ y ≤ d) :
    lo op a c d ≤ applyOp op x y ∧ applyOp op x y ≤ hi op b c d := by
  cases op <;> simp [lo,hi,applyOp] <;> omega

inductive Flag where | ok | low | high

def checked (m M x : Int) : Flag × Int :=
  if x < m then (.low, x + (M - m + 1))
  else if M < x then (.high, x - (M - m + 1))
  else (.ok,x)

def trim (top : Bool) (m M x : Int) : Flag × Int :=
  if top then (if x = M+1 then (.high,m) else (.ok,x))
  else (if x = m-1 then (.low,M) else (.ok,x))

def plan (top : Bool) (m M l h : Int) : Prop :=
  if top then m ≤ l ∧ h = M+1 else l = m-1 ∧ h ≤ M

theorem whole {a b c d x y m M : Int} (op : Op) (top : Bool)
    (width : m ≤ M) (hx : a ≤ x ∧ x ≤ b) (hy : c ≤ y ∧ y ≤ d)
    (guard : plan top m M (lo op a c d) (hi op b c d))
    (k : Flag × Int → α) :
    k (checked m M (applyOp op x y)) = k (trim top m M (applyOp op x y)) := by
  have bounds := rectangle op hx hy
  apply congrArg k
  cases top <;> simp [plan,checked,trim] at guard ⊢
  all_goals repeat' split
  all_goals first | rfl | omega | (congr 1 <;> omega)

theorem outside (m M : Int) (width : m ≤ M) :
    checked m M (M+2) ≠ trim true m M (M+2) ∧
    checked m M (m-2) ≠ trim false m M (m-2) := by
  simp [checked,trim,show ¬ M+2 < m by omega,show m-2 < m by omega,
        show M < M+2 by omega]

#print axioms Exclude.whole
#print axioms Exclude.outside
end Exclude
