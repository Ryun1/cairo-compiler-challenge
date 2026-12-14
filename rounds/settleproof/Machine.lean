import Terms

-- Extension of stakeproof/Walk.lean for spans, metered recursion and
-- constant as well as variable division. Share its instruction decoder.

namespace Settle
open Checked Checked.Translation Checked.DivMod Dynamic

-- A dynamic division site includes its entire instruction slice and
-- hint record. Other hints are private to a single instruction.
inductive Recipe where
  | allocate (dst : Ref)
  | less (v : Ref) (bound : Nat) (dst : Ref)
  | shifted (bound : Nat) (v : Ref) (bias : Nat) (dst : Ref)
  | limbs (v : Ref) (base : Nat) (hi lo : Ref)
  | lowerBound (minimum : Nat) (v dst : Ref)
  | division (v : Dynamic.Site)
  | fixed (v : Slots.Kernel.Window)

open Weight (Segment Ins decodeAt)

structure Image where
  segments : List Segment
  hints : List (Nat × Recipe)

def Image.segment (image : Image) (pc : Nat) : Option Segment :=
  image.segments.find? (fun s => s.start ≤ pc && pc < s.start+s.words.length)

def Image.hint (image : Image) (pc : Nat) : Option Recipe :=
  (image.hints.find? (fun v => v.1=pc)).map Prod.snd

inductive Slot where
  | term (e : Term)
  | builtin (offset : Nat)
  | panic (offset : Nat)
  | frame (fp : Int)
  | ret (pc : Nat)
  | halt (offset : Nat)
  | start (offset : Nat)
  | stop
  | used

structure Frame where
  pc : Nat
  ap : Int
  fp : Int
  stack : List (Int × Slot)
  checks : Nat
  split : Bool
  allocated : Bool
  panic : Option Nat
  canRead : Bool

def entry : Nat := 980

def initial : Frame :=
  ⟨entry,8,8,[(0,.builtin 0),(1,.term .gas),(2,.start 0),(3,.stop),
    (4,.term .low),(5,.term .high),(6,.frame 0),(7,.halt 0)],
    0,false,false,none,false⟩

def Frame.addr (m : Frame) (r : Ref) : Int := (if r.fp then m.fp else m.ap)+r.off

def Frame.read (m : Frame) (a : Int) : Option Slot :=
  (m.stack.find? (fun item => item.1=a)).map Prod.snd

def Frame.term (m : Frame) (a : Int) : Option Term := do
  let .term v ← m.read a | none
  return v

def Frame.fresh (m : Frame) (a : Int) (v : Slot) : Option Frame := do
  guard (a ≥ 0 && (m.read a).isNone)
  return { m with stack := (a,v)::m.stack }

inductive Step where
  | done (v : Node)
  | next (m : Frame)
  | event (wrap : Node → Node) (m : Frame)
  | branch (wrap : Node → Node → Node) (zero nz : Frame)

def checkedBase (m : Frame) (slot : Int) : Option Unit := do
  let .builtin count ← m.read slot | none
  guard (count=m.checks)

-- A terminal packet has RC, gas, tag and four cells. A successful
-- empty-span case returns its unchanged cursors and the two limbs.
def finish (m : Frame) : Option Step := do
  let .frame caller ← m.read (m.fp-2) | none
  match ← m.read (m.fp-1) with
  | .ret back => return .next { m with pc := back, fp := caller }
  | .halt 0 =>
    guard (caller=0 ∧ m.fp=8)
    checkedBase m (m.ap-7)
    let g ← m.term (m.ap-6)
    match ← m.term (m.ap-5) with
    | .num 0 =>
      guard (!m.allocated && m.panic.isNone && !m.canRead)
      let .start 0 ← m.read (m.ap-4) | none
      let .stop ← m.read (m.ap-3) | none
      let bottom ← m.term (m.ap-2)
      let top ← m.term (m.ap-1)
      return .done (.emit false g bottom top m.checks)
    | .num 1 =>
      let .num 0 ← m.term (m.ap-4) | none
      let .num 0 ← m.term (m.ap-3) | none
      let .panic 0 ← m.read (m.ap-2) | none
      let .panic 1 ← m.read (m.ap-1) | none
      let some tag := m.panic | none
      return .done (.error g tag m.checks)
    | _ => none
  | _ => none

def retWord : Nat := 0x208b7fff7fff7ffe

-- A tail call must push the same builtin, the complete residual span,
-- the right gas and balance, then pass the result through a bare ret.
def recurse (m : Frame) (s : Segment) : Option Step := do
  guard (m.canRead && !m.allocated && m.panic.isNone && m.fp=8)
  let .frame 0 ← m.read (m.fp-2) | none
  let .halt 0 ← m.read (m.fp-1) | none
  let returnWord ← s.words[m.pc+2-s.start]?
  guard (returnWord=retWord)
  checkedBase m (m.ap-6)
  let g ← m.term (m.ap-5)
  let .start 4 ← m.read (m.ap-4) | none
  let .stop ← m.read (m.ap-3) | none
  let bottom ← m.term (m.ap-2)
  let top ← m.term (m.ap-1)
  guard (m.stack.all fun e => e.1<m.ap)
  return .done (.emit true g bottom top m.checks)

def readWord : Int → Option Term
  | 0 => .some .amount
  | 1 => .some .units
  | 2 => .some .total
  | 3 => .some .bps
  | _ => none

def indirect (m : Frame) (dst base off : Int) : Option Step := do
  match ← m.read base with
  | .start 0 =>
    guard m.canRead
    let v ← readWord off
    return .next (← m.fresh dst (.term v))
  | .builtin n =>
    let v ← m.term dst
    guard ((n:Int)+off = (m.checks:Int))
    return .event (.check v) { m with checks := m.checks+1 }
  | .panic 0 =>
    guard (off=0 && m.allocated && m.panic.isNone)
    let .num tag ← m.term dst | none
    return .next { m with panic := some tag }
  | _ => none

def calculate (op : Nat) (left right : Slot) : Option Slot :=
  match op,left,right with
  | 1,.term a,.term b => some (.term (.add a b))
  | 2,.term a,.term b => some (.term (.mul a b))
  | 1,.builtin n,.term (.num k) => some (.builtin (n+k))
  | 1,.start 0,.term (.num 4) => some (.start 4)
  | 1,.panic n,.term (.num k) => some (.panic (n+k))
  | 1,.halt n,.term (.num k) => some (.halt (n+k))
  | _,_,_ => none

-- The destination was already present precisely for a reconstruction
-- or a contradiction. Do not accept a second store as an overwrite.
def assign (m : Frame) (dst : Int) (v : Slot) : Option Step := do
  match m.read dst,v with
  | none,.used => none
  | none,_ => return .next (← m.fresh dst v)
  | some (.term a),.term b => return .event (.eq a b) m
  | some (.halt a),.halt b =>
    -- Only admit the canonical contradiction on the saved caller PC.
    -- Other pointer arithmetic, even an unequal pair, is out of scope.
    guard (a=0 ∧ b=1)
    return .done .reject
  | _,_ => none

def binary (m : Frame) (op : Nat) (dst left : Int) (b : Slot) : Option Step := do
  match m.read left with
  | some a => assign m dst (← calculate op a b)
  | none =>
    -- Solve a missing scalar by subtraction. A span difference is
    -- defined solely between the start and end of the same span.
    guard (op=1)
    match ← m.read dst,b with
    | .term x,.term y => return .next (← m.fresh left (.term (.sub x y)))
    | .stop,.start 0 => return .next (← m.fresh left (.term .length))
    | _,_ => none

def assertion (m : Frame) (i : Ins) : Option Step := do
  let f := i.flags
  guard (f/4096=4 ∧ f%2048<128)
  let dst := m.addr i.a
  let left := m.addr i.b
  let op := (f/32)%4
  let mode := (f/4)%8
  let out := { m with
    pc := m.pc + (if mode=1 then 2 else 1)
    ap := m.ap + (if f.testBit 11 then 1 else 0) }
  if mode=0 then
    guard (op=0)
    indirect out dst left i.last
  else
    let b ← match mode with
      | 1 => do pure (.term (.num (← i.imm)))
      | 2 => m.read (m.fp+i.last)
      | 4 => m.read (m.ap+i.last)
      | _ => none
    if op=0 then
      guard (i.b.off=(-1))
      assign out dst b
    else binary out op dst left b

-- A comparison hint writes a private flag exactly where the current
-- conditional reads it. Mark it used, so no later expression can read it.
def branch (m : Frame) (i : Ins) (recipe : Option Recipe) : Option Step := do
  guard (i.b.off=(-1))
  let jump ← i.imm
  let cell := m.addr i.a
  let (state,wrap,view) ← match recipe with
    | none => do
      let v ← m.term cell
      pure (m,Node.test v,decide (v=.length))
    | some (.lowerBound limit v dst) => do
      guard (dst=i.a ∧ ¬ dst.fp)
      let x ← m.term (m.addr v)
      pure (← m.fresh cell .used,Node.pick true (.num limit) x,false)
    | some (.less v limit dst) => do
      guard (dst=i.a ∧ ¬ dst.fp)
      let x ← m.term (m.addr v)
      pure (← m.fresh cell .used, Node.pick false x (.num limit),false)
    | some (.shifted limit v bias dst) => do
      guard (dst=i.a ∧ ¬ dst.fp)
      let x ← m.term (m.addr v)
      pure (← m.fresh cell .used,Node.pick true (.num limit) (.add x (.num bias)),false)
    | _ => none
  let out := { state with ap := state.ap + if i.flags=2566 then 1 else 0 }
  return .branch wrap { out with pc := m.pc+2 } { out with pc := (m.pc+jump)%prime, canRead := m.canRead || view }

def bump (m : Frame) (i : Ins) (recipe : Option Recipe) : Option Step := do
  guard (i.a.off=(-1) ∧ i.b.off=(-1))
  let inc ← i.imm
  guard (0<inc ∧ inc≤40)
  let state ← match recipe with
    | none => some m
    | some (.allocate dst) => do
      guard (!m.allocated)
      let fresh ← m.fresh (m.addr dst) (.panic 0)
      pure { fresh with allocated := true }
    | _ => none
  return .next { state with pc := state.pc+2, ap := state.ap+(inc:Int) }

def limbs (m : Frame) (i : Ins) (v : Ref) (base : Nat) (hi lo : Ref) : Option Step := do
  guard (!m.split && base=W)
  let x ← m.term (m.addr v)
  let put ← m.fresh (m.addr hi) (.term .hi)
  let put ← put.fresh (m.addr lo) (.term .lo)
  let some (.event check out) := assertion { put with split := true } i | none
  return .event (fun body => .guess x (check body)) out

-- Opaque scratch locations ensure the continuation cannot read any
-- projected witness. The only exposed outputs are the updated RC
-- pointer (a relocated reference), quotient and remainder.
def reserve (m : Frame) : Nat → Option Frame
  | 0 => some m
  | n+1 => do
    let fresh ← m.fresh m.ap .used
    reserve { fresh with ap := m.ap+1 } n

def summary (m : Frame) (image : Image) (s : Segment) (v : Dynamic.Site) : Option Step := do
  guard (v.pc=m.pc && v.valid)
  guard ((s.words.drop (m.pc-s.start)).take v.words.length = v.words)
  guard (image.hints.all fun pair =>
    pair.1≤m.pc || m.pc+v.words.length≤pair.1)
  let x ← m.term (m.addr v.x)
  let d ← m.term (m.addr v.d)
  let .builtin base ← m.read (m.addr v.ptr) | none
  guard ((base:Int)+v.index=(m.checks:Int))
  let state ← reserve m (v.delta-2)
  let state ← state.fresh state.ap (.term (.div x d))
  let state ← state.fresh (state.ap+1) (.term (.rem x d))
  let out := { state with
     pc := m.pc+v.words.length,
     ap := state.ap+2, checks := state.checks+v.plan.rcs.toNat }
  let .builtin post ← out.read (out.addr v.nextPtr) | none
  guard ((post:Int)+v.nextIndex=(out.checks:Int))
  return .event (.divide v.plan x d) out

def constant (m : Frame) (image : Image) (s : Segment) (v : Slots.Kernel.Window) :
    Option Step := do
  guard (v.pc=m.pc && v.valid)
  guard ((s.words.drop (m.pc-s.start)).take v.words.length = v.words)
  guard (image.hints.all fun pair =>
    pair.1≤m.pc || m.pc+v.words.length≤pair.1)
  let x ← m.term (m.addr v.input)
  let .builtin base ← m.read (m.addr v.ptr) | none
  guard ((base:Int)+v.index=(m.checks:Int))
  let state ← m.fresh m.ap (.term (.div x (.num v.d)))
  let state ← state.fresh (m.ap+1) (.term (.rem x (.num v.d)))
  let out ← reserve { state with ap := m.ap+2 } 2
  return .event (.fixed x v.d) { out with pc := m.pc+v.words.length, checks := m.checks+3 }

def step (image : Image) (m : Frame) : Option Step := do
  let s ← image.segment m.pc
  let i ← decodeAt s m.pc
  let shape := image.hint m.pc
  if i.flags=518 || i.flags=519 || i.flags=2566 then
    branch m i shape
  else if i.flags=1031 then bump m i shape
  else
    match shape with
    | some (.fixed v) => constant m image s v
    | some (.division v) => summary m image s v
    | some (.limbs v b h l) => limbs m i v b h l
    | some _ => none
    | none =>
      match i.flags with
      | 8331 => do
        guard (s.words[m.pc-s.start]?=some retWord)
        finish m
      | 4356 => do
        guard (i.a.off=0 ∧ i.b.off=1)
        let off ← i.imm
        if (m.pc+off)%prime=entry then return ← recurse m s
        let entry ← m.fresh m.ap (.frame m.fp)
        let entry ← entry.fresh (m.ap+1) (.ret (m.pc+2))
        return .next { entry with pc := (m.pc+off)%prime, ap := m.ap+2, fp := m.ap+2 }
      | 263 => do
        guard (i.a.off=(-1) ∧ i.b.off=(-1))
        let off ← i.imm
        return .next { m with pc := (m.pc+off)%prime }
      | _ => assertion m i

def walk (image : Image) : Nat → Frame → Option Node
  | 0,_ => none
  | fuel+1,m => do
    match ← step image m with
    | .done tree => return tree
    | .next out => walk image fuel out
    | .event f out => return f (← walk image fuel out)
    | .branch f zero nz => return f (← walk image fuel zero) (← walk image fuel nz)

end Settle
