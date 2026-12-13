namespace Checked.Tail

inductive Op where
  | disable | meter | recur | ret | jump
  | store (ty : Nat)
  | rename (ty : Nat)
  | other (atom : Nat)
  deriving DecidableEq

structure Edge where
  target : Option Nat
  outputs : List Nat
  deriving DecidableEq

structure Row where
  op : Op
  args : List Nat
  branches : List Edge
  deriving DecidableEq

def straight (op : Op) (args outs : List Nat) : Row := ⟨op,args,[⟨none,outs⟩]⟩

-- Indices are function relative. Explicit body edges must be forward
-- edges with no target inside the old two-instruction tail sequence.
def safeEdges (src : List Row) (idx : Nat) : Bool :=
  src.zipIdx.all fun (row,i) =>
    row.branches.all fun e =>
      match e.target with
      | none => true
      | some pc => decide (i < pc ∧ pc < src.length ∧ pc ≠ idx ∧ pc ≠ idx+1)

def adjust (relocate : Nat → Nat) (row : Row) : Row :=
  {row with branches := row.branches.map fun e =>
    {e with target := e.target.map relocate}}

structure Plan where
  moves : List Move
  params : List (Nat × Nat)
  results : List Nat
  idx : Nat
  before : List Row
  after : List Row

-- Keep the original entry suffix after a complete copy of the
-- loop. Recalculate both sets of exit labels independently.
def Plan.expand (p : Plan) : List Row :=
  let n := p.moves.length
  let header := p.idx+n
  let next := p.moves.map fun a => straight (.rename a.ty) [a.src] [a.dst]
  let back := Row.mk .jump [] [⟨some header,[]⟩]
  let second := p.before.map (adjust fun pc =>
    header + (pc-1) + (if pc ≤ p.idx then 0 else n-1))
  let loop := ((second.take p.idx).drop 1) ++ next ++ [back] ++ second.drop (p.idx+2)
  let first := p.before.map (adjust fun pc =>
    if pc ≤ p.idx then pc else pc - 2 + n + loop.length)
  first.take p.idx ++ next ++ loop ++ first.drop (p.idx+2)

def Plan.valid (p : Plan) : Bool :=
  let ms := p.moves
  let src := p.before
  let idx := p.idx
  decide (ms ≠ [] ∧ (names ms).Nodup ∧
    p.params = ms.map (fun m => (m.dst,m.ty)) ∧
    src[0]? = some (straight .disable [] []) ∧
    (src[1]?.map Row.op) = some .meter ∧
    (src.map Row.op).count .meter = 1 ∧
    (src.map Row.op).count .recur = 1 ∧
    (src.map Row.op).count .jump = 0 ∧
    1 < idx ∧
    src[idx]? = some (straight .recur (ms.map Move.src) p.results) ∧
    src[idx+1]? = some ⟨.ret,p.results,[]⟩ ∧
    safeEdges src idx = true ∧ p.after = p.expand)

-- Full instruction encodings use offset bias 2^15 and signed rel
-- immediates, as produced by the Cairo assembler before relocation.
def instruction (flags : Nat) (a b c : Int) : Int :=
  flags * 2^48 + (c+32768) * 2^32 + (b+32768)*65536 + (a+32768)

structure Binding where
  inSlots : List Int
  outSlots : List Int
  starts : List Nat
  ends : List Nat
  deriving DecidableEq

structure Encoded where
  srcEntry : Nat
  callPc : Nat
  call : List Int
  entry : Nat
  header : Nat
  first : Binding
  jumpPc : Nat
  jump : List Int
  back : Binding

def slots (width : Nat) : List Int :=
  (List.range width).map fun (i : Nat) => (i : Int) - width

def placed (ms : List Move) (pc : Nat) : Binding :=
  let w := (ms.map Move.width).sum
  let pcs := List.replicate ms.length pc
  ⟨slots w,slots w,pcs,pcs⟩

def matchesCode (ms : List Move) (e : Encoded) : Bool :=
  let w := (ms.map Move.width).sum
  decide (0 < w ∧ w ≤ 32766 ∧ e.srcEntry < e.callPc ∧
    e.call = [instruction 4356 0 1 1,(e.srcEntry : Int) - e.callPc,
              instruction 8331 (-2) (-1) (-1)] ∧
    e.entry < e.header ∧ e.header < e.jumpPc ∧
    e.jump = [instruction 263 (-1) (-1) 1, (e.header : Int) - e.jumpPc] ∧
    e.first = placed ms e.header ∧ e.back = placed ms e.jumpPc)

-- The first transfer is a fallthrough with zero code. The second
-- targets the exact same header. Both move the same complete AP slice.
def CodeFacts (ms : List Move) (e : Encoded) : Prop :=
  e.srcEntry < e.callPc ∧ e.entry < e.header ∧ e.header < e.jumpPc ∧
  (e.callPc : Int) + e.call[1]! = e.srcEntry ∧
  (e.jumpPc : Int) + e.jump[1]! = e.header ∧
  e.first = placed ms e.header ∧ e.back = placed ms e.jumpPc ∧
  e.first.outSlots = e.back.outSlots

theorem encoding (ms : List Move) (e : Encoded) (h : matchesCode ms e) : CodeFacts ms e := by
  simp only [matchesCode,decide_eq_true_eq] at h
  obtain ⟨_,_,old,call,entry,new,jump,first,back⟩ := h
  refine ⟨old,entry,new,?_,?_,first,back,?_⟩
  · rw [call]
    change (e.callPc : Int) + ((e.srcEntry : Int) - e.callPc) = _
    omega
  · rw [jump]
    change (e.jumpPc : Int) + ((e.header : Int) - e.jumpPc) = _
    omega
  · rw [first,back]
    rfl

def Certified (p : Plan) (e : Encoded) : Prop :=
  p.valid = true ∧ matchesCode p.moves e = true ∧
  p.after = p.expand ∧ CodeFacts p.moves e ∧
  (∀ (α : Type) (m : Env α) (a : Move), a ∈ p.moves →
    serial p.moves m a.dst = m a.src ∧ serial p.moves m a.src = none) ∧
  ∀ (α β ε : Type) (body : Body α β ε) (env : Env α) (events : List ε) (result : β),
    Calls p.moves body env events result ↔ Jumps p.moves body env events result

theorem certify (p : Plan) (e : Encoded) (ok : p.valid) (code : matchesCode p.moves e) :
    Certified p e := by
  refine ⟨ok,code,?_⟩
  simp only [Plan.valid,decide_eq_true_eq] at ok
  obtain ⟨_,nd,_,_,_,_,_,_,_,_,_,_,eq⟩ := ok
  exact ⟨eq,encoding _ _ code,fun _ => resources _ nd,fun _ _ _ => simulation _ nd⟩

#print axioms certify
end Checked.Tail
