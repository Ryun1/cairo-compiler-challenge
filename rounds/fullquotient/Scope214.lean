import Exact214

namespace DigitImage
open Settle Release
local notation "R" => (2^128 : Nat)
local notation "K" => (2^64 : Nat)

-- A separate projection exposes the source-level value or exact panic.
inductive Outcome where
  | divisionError | someValue (v : Nat) | overflow
  deriving DecidableEq

def policy (x y d : Nat) :=
  if d=0 then Outcome.divisionError else
  if x*y/d<R then Outcome.someValue (x*y/d) else Outcome.overflow

def observe : StepResult → Option Outcome
  | ⟨.fail 0 tag,_⟩ => if tag=divisionByZero then some .divisionError else none
  | ⟨.stop ⟨0,v,0⟩,_⟩ => some (.someValue v)
  | ⟨.stop ⟨0,0,1⟩,_⟩ => some .overflow
  | _ => none

theorem projects (x y d : Nat) :
    observe (measured x y d)=some (policy x y d) ∧ (measured x y d).rc≤18 := by
  by_cases zero : d=0
  · simp [measured,policy,zero,panic,observe]
  by_cases short : d<K
  · by_cases small : hi x y<R
    · by_cases good : x*y/d<R <;>
        simp [measured,policy,zero,short,small,checked,good,success,absent,observe]
    have big := fail_early x y d (Nat.pos_of_ne_zero zero) short (Nat.le_of_not_gt small)
    simp [measured,policy,zero,short,small,absent,observe,Nat.not_lt_of_le big]
  · by_cases good : x*y/d<R <;>
      simp [measured,policy,zero,short,checked,good,success,absent,observe]

theorem covered (x y d : Nat) (hx : x<R) (hy : y<R) (hd : d<R) :
    ¬expected.uncovered (args x y d) 0 0 := by
  intro bad
  have impossible (z : StepResult) := (verified x y d hx hy hd false z).mp
      (unconstrained _ z _ _ _ bad)
  have conflict : StepResult.mk (.fail 0 0) 0 = StepResult.mk (.fail 0 0) 1 :=
    (impossible _).trans (impossible _).symm
  contradiction

def ready (image : Image) (pc : Nat) : Bool :=
  let lengths := image.segments.map (fun s => s.words.length)
  image.hints.all (fun h => h.2.allowed) &&
  decide ((image.hints.map Prod.fst).Nodup ∧ image.hints.length=16 ∧
          (lengths=[7,5,214] ∨ lengths=[7,214,5])) &&
  image.segments.any (fun s => s.start=pc && s.words.length=214)

theorem valid (image : Image) (pc : Nat) (ok : ready image pc) :
    ∀ pair ∈ image.hints, pair.2.sound := by
  simp only [ready,Bool.and_eq_true,List.all_eq_true] at ok
  intro pair mem
  have h := ok.1.1 pair mem
  cases kind : pair.2 <;> rw [kind] at h
  case division v => exact Weight.lower_division _ h
  case fixed v => exact Slots.Kernel.certify _ h
  all_goals exact True.intro

def shapes (pc : Nat) (item : Nat × Header) :=
  Release.frame item.2 item.1 pc [.rc,.u128,.u128,.u128]
    [.rc,.either (.wrapper (.either .u128 .empty)) packet] 4 4

def recognized (image : Image) (pc : Nat) : Bool :=
  decide (parse image 140 (start pc)=some (expected,image.expected))

def Certified (image : Image) (pc : Nat) (headers : List (Nat × Header)) :=
  headers.length>0 ∧ headers.all (shapes pc) ∧ ready image pc ∧
  (∀ pair ∈ image.hints, pair.2.sound) ∧
  ∃ tree, parse image 140 (start pc)=some (tree,image.expected) ∧
    ∀ x y d : Nat, x<R → y<R → d<R →
      ¬tree.uncovered (args x y d) 0 0 ∧
      observe (measured x y d)=some (policy x y d) ∧ (measured x y d).rc≤18 ∧
      ∀ mode z, tree.run (args x y d) mode z 0 0 ↔ z=measured x y d

theorem certify (image : Image) (pc : Nat) (headers : List (Nat × Header))
    (typed : headers.length>0 ∧ headers.all (shapes pc))
    (layout : ready image pc) (binding : recognized image pc) :
    Certified image pc headers := by
  refine ⟨typed.1,typed.2,layout,valid _ _ layout,expected,of_decide_eq_true binding,?_⟩
  intro x y d hx hy hd
  exact ⟨covered _ _ _ hx hy hd,(projects _ _ _).1,(projects _ _ _).2,
    verified x y d hx hy hd⟩

#print axioms certify
end DigitImage
