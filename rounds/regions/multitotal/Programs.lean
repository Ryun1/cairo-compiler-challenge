namespace Collective.Programs
open Signed Signed.Totals
open Collective.Encode
open Collective.Encode.Kind Collective.Encode.Shape

def output : Kind → Range
  | unsigned64 => ⟨0,2^64-1⟩
  | unsigned128 => ⟨0,2^128-1⟩
  | signed64 => width (2^63)
  | signed128 => width (2^127)

-- Direct copies are multiplication by one. For a product the
-- certificate must cover every corner, even off the correlation
-- diagonal when both input values happen to be the same.
structure Term where
  left : Range
  right : Range
  interval : Range
  kind : Kind
  op : Op := .add

def lane (e : Term) : Slot := ⟨e.op,e.interval,output e.kind⟩

def u : Range := ⟨0,2^32-1⟩
def i : Range := width (2^31)
def count : Term := ⟨u,⟨1,1⟩,u,unsigned64,.add⟩
def delta : Term := ⟨i,⟨1,1⟩,i,signed64,.add⟩
def charge : Term := ⟨u,u,⟨0,(2^32-1)^2⟩,unsigned128,.add⟩
def dot : Term := ⟨i,i,⟨-(2^31)*(2^31-1),2^62⟩,signed128,.add⟩
def debit : Term :=
  ⟨u,i,⟨-(2^31)*(2^32-1),(2^31-1)*(2^32-1)⟩,signed128,.sub⟩

def rows : Shape → List Term
  | positions => [count,count]
  | movements => [delta,delta]
  | moments => [delta,dot]
  | revenue => [count,charge]
  | covariance => [delta,delta,dot,dot,dot]
  | inventory => [count,delta,debit]
  | risk => [delta,delta,dot]

def good (e : Term) :=
  rectangle e.left e.right e.interval ∧
  safe e.op e.interval (output e.kind) (2^32-1) ∧
  (output e.kind).hi - (output e.kind).lo < P

theorem layout (s : Shape) :
    (rows s).map (·.kind) = (projections s).map (·.kind) ∧
    (rows s).length = n s := by
  cases s <;> constructor <;> rfl

theorem verified (s : Shape) (e : Term) (h : e ∈ rows s) : good e := by
  have each : good count ∧ good delta ∧ good charge ∧ good dot ∧ good debit := by
    simp only [good,rectangle,inside,safe,subset,prefixRange,band,output,count,delta,charge,dot,debit]
    decide +kernel
  cases s <;> simp [rows] at h <;> rcases h with (rfl|rfl|rfl|rfl|rfl) <;> simp [each]

variable (s : Shape)
abbrev Index := Fin (rows s).length
def plans (j : Index s) := lane ((rows s).get j)

theorem certified : certificate (plans s) (2^32-1) := by
  intro j
  exact (verified s _ (List.get_mem _ j)).2

theorem amount (j : Index s) (a b : Int)
    (ha : inside ((rows s).get j).left a) (hb : inside ((rows s).get j).right b) :
    inside (plans s j).term (a*b) := by
  exact corners _ _ _ _ _ ha hb (verified s _ (List.get_mem _ j)).1

theorem equivalent {σ : Type} (body : Nat → σ → Frame (Index s) σ)
    (valid : ∀ i x trace amounts, body i x = .charges trace amounts → ready (plans s) amounts)
    (fuel : Nat) (x : σ) :
    original (plans s) (2^32-1) body fuel 0 x (fun _ => 0) =
    promoted (plans s) (2^32-1) body fuel 0 x (fun _ => 0) :=
  initial _ _ _ (certified s) valid _ _ _ (Nat.zero_le _)

#print axioms Collective.Programs.certified
#print axioms Collective.Programs.amount
#print axioms Collective.Programs.equivalent
end Collective.Programs

-- The cast at each certified exit must take its success arm, for any
-- flag and any auxiliary witness admitted by its range constraints.
namespace Collective.Projection
open Signed Signed.Totals
open Signed.Totals.Projection

theorem signed64 (x : Int) (flag : Nat) (fits : inside (width (2^63)) x) :
    admits (2^63) Checked.Reduction.A (Checked.Reduction.B (2^64))
      (x%P).toNat flag ↔ flag ≠ 0 :=
  (Signed.Totals.Projection.projection _ _ _ _ _ (by decide) (by decide) (by decide) fits).1

theorem signed128 (x : Int) (flag : Nat) (fits : inside (width (2^127)) x) :
    admits (2^127) (Checked.Reduction.A-1) (2*(Checked.Reduction.A-1)+1)
      (x%P).toNat flag ↔ flag ≠ 0 :=
  (Signed.Totals.Projection.projection _ _ _ _ _ (by decide) (by decide) (by decide) fits).1

theorem unsigned (x : Int) (bits flag : Nat) (mode : bits=64 ∨ bits=128)
    (fits : 0 ≤ x ∧ x < 2^bits) :
    Checked.Reduction.permits (2^bits) (x%P).toNat flag ↔ flag ≠ 0 := by
  apply Index.Encode.projection _ _ _ mode
  rcases mode with rfl|rfl <;>
    rw [Int.emod_eq_of_lt fits.1 (by unfold P; omega)] <;> omega

#print axioms Collective.Projection.signed64
#print axioms Collective.Projection.signed128
#print axioms Collective.Projection.unsigned
end Collective.Projection
