import Cover
import Policy

namespace Settle
open Weight (Segment Ins decodeAt)
open Checked Checked.Translation Checked.DivMod Dynamic.Stake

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
    | some (.fixed v) => v.words.length
    | _ => if i.flags=4356 && (pc + i.imm.getD 0)%prime=entry then 3
           else if i.imm.isSome then 2 else 1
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
  | .fixed v => v.valid
  | _ => true

def Recipe.sound : Recipe → Prop
  | .division v => Weight.SoundSite v
  | .fixed v => Slots.Kernel.Certified v
  | _ => True

def ready (image : Image) : Bool :=
  image.hints.all (fun h => h.2.allowed) &&
  decide ((image.hints.map Prod.fst).Nodup ∧
          image.hints.length=13 ∧ image.segments.map (fun s => (s.start,s.words.length)) =
          [(573,5),(980,268),(1385,7),(1402,5),(1407,5),(1412,5),(1417,5),(1422,5)])

theorem prepared (image : Image) (h : ready image) :
    ∀ pair ∈ image.hints, pair.2.sound := by
  simp only [ready,Bool.and_eq_true,List.all_eq_true] at h
  intro pair mem
  have ok := h.1 pair mem
  cases shape : pair.2 <;> rw [shape] at ok
  case division v => exact Weight.lower_division _ ok
  case fixed v => exact Slots.Kernel.certify _ ok
  all_goals exact True.intro

-- Direct refinement of the captured function in the local execution
-- model, through any number of successful recursive continuations.
def Certified (image : Image) : Prop :=
  ready image ∧ (∀ pair ∈ image.hints, pair.2.sound) ∧
  coverage image 150 initial = some image.expected ∧
  ∃ tree, walk image 150 initial = some tree ∧
    (∀ i : Input, i.account.valid → i.row.valid →
      ¬tree.uncovered i 0 0 ∧ ∀ mode z, tree.run i mode z 0 0 ↔ z=source i) ∧
    ∀ rows s, Typed rows → s.valid →
      Bounds rows s (reference rows s) ∧
      (∀ mode z, exec tree mode rows s z ↔ z=reference rows s) ∧
      ((rows.length+1)*8360≤s.gas → ∀ mode z, exec tree mode rows s z →
        observe z = some (bill rows s.balance))

theorem certify (image : Image) (layout : ready image)
    (scope : coverage image 150 initial = some image.expected)
    (binding : walk image 150 initial = some spec) : Certified image := by
  refine ⟨layout,prepared _ layout,scope,spec,binding,?_,?_⟩
  · intro i a b
    exact ⟨all_covered _ a b,fun mode z => verified _ _ _ a b⟩
  · intro rows s typed safe
    refine ⟨metered _ _ safe,fun mode z => exact_result _ _ _ _ safe typed,?_⟩
    intro gas mode z result
    rw [(exact_result _ _ _ _ safe typed).mp result]
    exact projection rows s safe gas

#print axioms certify
end Settle
