import Settlement
import Route

namespace DigitImage
open Settle Dynamic

-- The common symbolic interpreter is register-polymorphic. Here the
-- three loaded argument registers are full u128s. There is no span,
-- caller-owned balance or gas input in this function.
def args (x y d : Nat) : Input :=
  ⟨⟨0,0,0⟩,0,⟨x,y,d,0⟩⟩

def start (pc : Nat) : Frame :=
  ⟨pc,6,6,[(0,.builtin 0),(1,.term .amount),(2,.term .units),(3,.term .total),
    (4,.frame 0),(5,.halt 0)],0,false,false,none,false⟩

-- The helper returns PanicResult<(Option<u128>,)> and the next RC
-- pointer. The tagged output uses exactly one payload or padding cell.
def returnFrame (m : Frame) : Option Step := do
  guard (m.fp=6 && m.ap=47 && !m.canRead)
  let .frame 0 ← m.read (m.fp-2) | none
  let .halt 0 ← m.read (m.fp-1) | none
  checkedBase m (m.ap-4)
  match ← m.term (m.ap-3) with
  | .num 0 =>
    guard (!m.allocated && m.panic.isNone)
    let tag ← m.term (m.ap-2)
    let value ← m.term (m.ap-1)
    guard (tag=.num 0 ∨ (tag=.num 1 ∧ value=.num 0))
    return .done (.emit false (.num 0) value tag m.checks)
  | .num 1 =>
    let .panic 0 ← m.read (m.ap-2) | none
    let .panic 1 ← m.read (m.ap-1) | none
    let some tag := m.panic | none
    return .done (.error (.num 0) tag m.checks)
  | _ => none

-- A split division owns an embedded TestLessThan at PC+6. Bind the
-- separate class record to the validated inner recipe and consume it
-- exactly once. No other interior hints may be hidden.
def consume (image : Image) (pc : Nat) : Option (Image × Scope) := do
  let scope ← localScope image pc
  if let some (.division site) := image.hint pc then
    if let .split _ := site.plan then
      let [.div _ _ _ _ _,.test pos q c dst] := site.hints | none
      guard (pos=pc+6 && pos<pc+site.words.length)
      let some (.less a k b) := image.hint pos | none
      guard (a=q ∧ k=c ∧ b=dst)
      let rest := image.hints.filter (fun pair => pair.1≠pos)
      guard (rest.length+1=image.hints.length)
      return ({ image with hints:=rest },scope.union ⟨0,bits pos 1⟩)
  return (image,scope)

def instruction (image : Image) (m : Frame) : Option Step := do
  let s ← image.segment m.pc
  let i ← Weight.decodeAt s m.pc
  if i.flags=8331 && m.fp=6 then
    guard ((image.hint m.pc).isNone && s.words[m.pc-s.start]?=some retWord)
    returnFrame m
  else
    if i.flags=4356 then
      let off ← i.imm
      guard ((m.pc+off)%Checked.prime≠Settle.entry)
    step image m

-- The recursive descent computes the node tree and the actually
-- consumed word and hint sets at once.
def parse (image : Image) : Nat → Frame → Option (Node × Scope)
  | 0,_ => none
  | fuel+1,m => do
    let (active,here) ← consume image m.pc
    match ← instruction active m with
    | .done n => return (n,here)
    | .next out =>
      let (n,s) ← parse image fuel out
      return (n,here.union s)
    | .event wrap out =>
      let (n,s) ← parse image fuel out
      return (wrap n,here.union s)
    | .branch wrap zero nz =>
      let (a,s) ← parse image fuel zero
      let (b,t) ← parse image fuel nz
      return (wrap a b,here.union (s.union t))

end DigitImage
