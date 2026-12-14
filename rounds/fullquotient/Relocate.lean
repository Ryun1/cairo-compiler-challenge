import Scope214
import Changes

namespace DigitImage
open Settle
local notation "P" => (2^251+17*2^192+1 : Nat)

-- Normalize precisely the two cross-function displacements after
-- validating both relative calls. No local offsets or arithmetic
-- immediates are ignored.
def checkedCall (s : Weight.Segment) (i dest : Nat) : Option (List Nat) := do
  let offset ← s.words[i+1]?
  guard (s.words[i]?=some 0x1104800180018000 ∧ offset<P ∧
         (s.start+i+offset)%P=dest)
  return s.words.set (i+1) 0

def relocated (image : Image) : Option (List Nat × List Nat × List Nat) := do
  let [normal] := image.segments.filter (fun s => s.words.length=214) | none
  let [panic] := image.segments.filter (fun s => s.words.length=5) | none
  let [alloc] := image.segments.filter (fun s => s.words.length=7) | none
  guard (image.segments.length=3)
  return (← checkedCall normal 4 panic.start,← checkedCall panic 2 alloc.start,alloc.words)

def audit (image : Image) (pc : Nat) :=
  recognized image pc &&
  (trials image).all (fun (loc,b) => !(recognized (change image loc b) pc)) &&
  image.hints.all (fun pair => !(recognized (omitHint image pair.1) pc))

-- Test inconsistent inner and outer records at each split division,
-- preserving the number and position of all hints.
def alterBound (image : Image) (loc : Nat) : Image :=
  {image with hints:=image.hints.map (fun (pc,r) =>
    match r with
    | .less ref c out => (pc, .less ref (if pc=loc then c+1 else c) out)
    | _ => (pc,r))}

end DigitImage
