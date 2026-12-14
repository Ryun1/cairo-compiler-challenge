import Changes
import Route

namespace Direct
open Settle

-- Inputs and proposed output digits use disjoint slots in the inherited
-- expression language. Nothing in these frames is a span or gas value.
def initial (pc : Nat) (args : List Term) : Frame :=
  let cells := [.builtin 0] ++ args.map Slot.term ++ [.frame 0,.halt 0]
  let n := (cells.length:Int)
  ⟨pc,n,n,cells.zipIdx |>.map (fun (v,i) => ((i:Int),v)),0,false,false,none,false⟩

def token (rc : Nat) : Node := .emit false (.num 0) (.num 0) (.num 0) rc

def observe (m : Frame) (ap : Int) (outputs : List Term) : Option Step := do
  guard (m.ap=ap && !m.canRead && !m.allocated && m.panic.isNone)
  let .frame 0 ← m.read (m.fp-2) | none
  let .halt 0 ← m.read (m.fp-1) | none
  let base := m.ap-(outputs.length:Int)
  checkedBase m (base-1)
  let mut node := token m.checks
  for (wanted,j) in outputs.zipIdx.reverse do
    let found ← m.term (base+j)
    node := Node.eq found wanted node
  return .done node

def op (image : Image) (m : Frame) (ap : Int) (outputs : List Term) : Option Step := do
  let s ← image.segment m.pc
  let i ← Weight.decodeAt s m.pc
  guard (i.flags≠4356)
  if i.flags=8331 then
    guard ((image.hint m.pc).isNone && s.words[m.pc-s.start]?=some retWord)
    observe m ap outputs
  else step image m

def read (image : Image) (ap : Int) (outputs : List Term) :
    Nat → Frame → Option (Node × Scope)
  | 0,_ => none
  | fuel+1,m => do
    let here ← localScope image m.pc
    match ← op image m ap outputs with
    | .done n => return (n,here)
    | .next out =>
      let (n,s) ← read image ap outputs fuel out
      return (n,here.union s)
    | .event wrap out =>
      let (n,s) ← read image ap outputs fuel out
      return (wrap n,here.union s)
    | .branch wrap zero nz =>
      let (a,s) ← read image ap outputs fuel zero
      let (b,t) ← read image ap outputs fuel nz
      return (wrap a b,here.union (s.union t))

def admissible (image : Image) : Bool :=
  image.hints.all (fun pair => pair.2.allowed) &&
  decide (image.hints.map Prod.fst).Nodup

theorem validated (image : Image) (ok : admissible image) :
    ∀ pair ∈ image.hints, pair.2.sound := by
  simp only [admissible,Bool.and_eq_true,List.all_eq_true] at ok
  intro pair mem
  have h := ok.1 pair mem
  cases kind : pair.2 <;> rw [kind] at h
  case division v => exact Weight.lower_division _ h
  case fixed v => exact Slots.Kernel.certify _ h
  all_goals exact True.intro

end Direct
