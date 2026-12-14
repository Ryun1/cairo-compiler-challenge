import Meter

namespace Weight
open Checked.DivMod Dynamic.Stake

-- Flat sets of bytecode word offsets and the instruction starts at
-- which each hint is consumed. A validated division covers the word
-- interval consumed by its concrete decoder.
def bits (pc length : Nat) : Nat := ((1 <<< length)-1) <<< pc

structure Scope where
  words : Nat
  hints : Nat
  deriving DecidableEq

def Scope.union (a b : Scope) : Scope :=
  ⟨a.words ||| b.words, a.hints ||| b.hints⟩

def Image.expected (image : Image) : Scope :=
  ⟨image.segments.foldl (fun mask s => mask ||| bits s.start s.words.length) 0,
   image.hints.foldl (fun mask pair => mask ||| bits pair.1 1) 0⟩

def localScope (image : Image) (pc : Nat) : Option Scope := do
  let s ← image.segment pc
  let i ← decodeAt s pc
  let hint := image.hint pc
  let width := match hint with
    | some (.division v) => v.words.length
    | _ => if i.imm.isSome then 2 else 1
  return ⟨bits pc width,if hint.isSome then bits pc 1 else 0⟩

def coverage (image : Image) : Nat → Frame → Option Scope
  | 0,_ => none
  | fuel+1,m => do
    let here ← localScope image m.pc
    match ← step image m with
    | .done _ => return here
    | .next out | .event _ out => return here.union (← coverage image fuel out)
    | .branch _ zero nz =>
      return here.union ((← coverage image fuel zero).union (← coverage image fuel nz))

def Recipe.allowed : Recipe → Bool
  | .division v => v.valid
  | _ => true

def Recipe.sound : Recipe → Prop
  | .division v => SoundSite v
  | _ => True

def ready (image : Image) : Bool :=
  image.hints.all (fun h => h.2.allowed) &&
  decide ((image.hints.map Prod.fst).Nodup ∧
          image.hints.length=14 ∧ image.segments.map (fun s => (s.start,s.words.length)) =
          [(38594,7),(42080,5),(47242,5),(54986,5),(69572,221)])

theorem prepared (image : Image) (h : ready image) :
    ∀ pair ∈ image.hints, pair.2.sound := by
  simp only [ready,Bool.and_eq_true,List.all_eq_true] at h
  intro pair mem
  have ok := h.1 pair mem
  cases shape : pair.2 <;> rw [shape] at ok
  case division v => exact lower_division _ ok
  all_goals exact True.intro

-- The local theorem certifies a specific symbolic evaluation. It
-- makes no claim about any other entry point of the containing class.
def Certified (image : Image) : Prop :=
  ready image ∧ (∀ pair ∈ image.hints, pair.2.sound) ∧
  coverage image 140 (initial 69572) = some image.expected ∧
  ∃ tree, walk image 140 (initial 69572)=some tree ∧ tree.builtin=18 ∧
    Paid ⟨0,2^128-1,1,1⟩ true (report .unwrap) tree 0 0 18 ∧
    ∀ i : Input, i.a<W → i.b<W → i.d<W → i.e<W →
      ¬tree.uncovered i 0 0 ∧
      ∀ mode z,
        (tree.run i mode z 0 0 ↔ z=report (policy i.a i.b i.d i.e)) ∧
        ((∃ n, Paid i mode z tree 0 0 n) ↔ tree.run i mode z 0 0) ∧
        (∀ n, Paid i mode z tree 0 0 n → n≤18)

theorem certify (image : Image) (layout : ready image)
    (scope : coverage image 140 (initial 69572) = some image.expected)
    (binding : walk image 140 (initial 69572) = some spec) : Certified image := by
  refine ⟨layout,prepared _ layout,scope,spec,binding,limitChecks,peak,?_⟩
  intro i a b d e
  have safe := all_covered i a b d e
  refine ⟨safe,?_⟩
  intro mode z
  refine ⟨verified i mode z a b d e,⟨?_,account safe⟩,?_⟩
  · rintro ⟨n,paid⟩
    exact (bounded paid).1
  · intro n paid
    rw [←limitChecks]
    exact (bounded paid).2

#print axioms certify
end Weight
