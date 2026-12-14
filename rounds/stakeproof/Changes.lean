import Scope

namespace Weight

def change (image : Image) (pc bit : Nat) : Image :=
  { image with segments := image.segments.map fun s =>
      if s.start≤pc && pc<s.start+s.words.length then
        { s with words := s.words.modify (pc-s.start) (fun w => w ^^^ (1 <<< bit)) }
      else s }

def omitHint (image : Image) (pc : Nat) : Image :=
  { image with hints := image.hints.filter (fun h => h.1≠pc) }

-- Deliberately check the symbolic evaluation itself. An omitted hint
-- must fail even without checking the number of retained hint records.
def corresponds (image : Image) : Bool :=
  decide (walk image 140 (initial 69572)=some spec) &&
  decide (coverage image 140 (initial 69572)=some image.expected)

def trials (image : Image) : List (Nat × Nat) :=
  let words := image.segments.flatMap (fun s => List.range' s.start s.words.length)
  words.flatMap (fun pc => [(pc,0),(pc,63)])

def escaped (image : Image) : List (Nat × Nat) × List Nat :=
  ((trials image).filter (fun (pc,b) => corresponds (change image pc b)),
   (image.hints.map Prod.fst).filter (fun pc => corresponds (omitHint image pc)))

end Weight
