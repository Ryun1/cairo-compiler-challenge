/- Independent Stone assembler for four emitted callers and their exact
   recursive helpers. Signed relative offsets are retained as in the
   assembler sidecar. Allocation and comparison hints are checked by
   review.py, independently of these bytecode templates. -/
namespace ViewCode
abbrev Words := List Int

def word (a b c flags : Int) :=
  (a + 32768) + (b + 32768)*2^16 + (c + 32768)*2^32 + flags*2^48

def ret : Words := [word (-2) (-1) (-1) (8192+128+8+2+1)]
def alloc : Words := [word (-1) (-1) 1 (1024+4+2+1), 1]
def ap (n : Int) : Words := [word 0 (-1) n (16384+2048+2+16)]
def fp (n : Int) : Words := [word 0 (-1) n (16384+2048+2+8)]
def lit (k : Int) : Words := [word 0 (-1) 1 (16384+2048+2+4), k]
def addF (n k : Int) : Words := [word 0 n 1 (16384+2048+2+32+4), k]
def addA (n k : Int) : Words := [word 0 n 1 (16384+2048+32+4), k]
def minus (endAt beginAt : Int) : Words := [word endAt 0 beginAt (16384+2048+1+32+8)]
def debit (cost : Int) : Words := [word (-7) 0 1 (16384+2048+1+32+4), cost]
def call (d : Int) : Words := [word 0 1 1 (4096+256+4), d]
def go (d : Int) : Words := [word (-1) (-1) 1 (256+4+2+1), d]
def nz (atAp offset : Int) : Words := [word atAp (-1) 1 (512+4+2), offset]
def charge : Words := [word 0 (-1) 1 (512+4+2+2048), 7]
def read (p i : Int) : Words := [word 0 p i (16384+2048+2)]
def write (x p i : Int) : Words := [word x p i (16384+2)]

/- The cursor form has [start, end, dst, next] and returns both pairs.
   The simple form has [dst, next, start, end] and returns only the owner. -/
structure Layout where
  metered : Bool
  cursor : Bool
  wide : Bool

def Layout.width (s : Layout) : Int := if s.wide then 2 else 1
def Layout.cost (s : Layout) : Int := 1370 + 200 * s.width
def Layout.start (s : Layout) : Int := if s.cursor then -6 else -4
def Layout.next (s : Layout) : Int := if s.cursor then -3 else -5

def invoke (s : Layout) (pc target : Int) : Words :=
  let g : Int := if s.metered then 2 else 0
  let src := fp (-4) ++ fp (-3)
  let empty := fun n => ap n ++ ap (n-1)
  let args := if s.cursor then src ++ empty (-3-g) else empty (-1-g) ++ src
  let implicit := if s.metered then fp (-6) ++ fp (-5) else []
  let pre := alloc ++ implicit ++ args
  let k : Int := if s.cursor then -7 else -5
  let project := fun tag => ap k ++ ap k ++ lit tag ++ ap (-5) ++ ap (-5) ++ ret
  let post := if s.metered then nz (k+2) 9 ++ project 0 ++ project 1 else ret
  pre ++ call (target - pc - (pre.length : Int)) ++ post

def transfer (s : Layout) : Words :=
  let cells := if s.wide then
      read s.start 0 ++ read s.start 1 ++ write (-2) s.next 0 ++ write (-1) s.next 1
    else read s.start 0 ++ write (-1) s.next 0
  let gas := if s.metered then addF (-8) 1 ++ ap (-3-s.width) else []
  let src := addF s.start s.width ++ fp (s.start + 1)
  let dst := fp (s.next - 1) ++ addF s.next s.width
  cells ++ gas ++ (if s.cursor then src ++ dst else dst ++ src)

def done (s : Layout) : Words :=
  let gas := if s.metered then addF (-8) 1 ++ addA (-3) (s.cost + 700) ++ lit 0 else []
  let cursor := if s.cursor then fp (-6) ++ fp (-5) else []
  gas ++ cursor ++ fp (s.next - 1) ++ fp s.next ++ ret

def failure (s : Layout) (pc panic : Int) : Words :=
  let cursor := if s.cursor then lit 0 ++ lit 0 else []
  let k := if s.cursor then -7 else -5
  call (panic-pc) ++ addF (-8) 1 ++ fp (-7) ++ lit 1 ++ cursor ++ ap k ++ ap k ++ ret

def loop (s : Layout) (pc panic : Int) : Words :=
  let header : Int := if s.metered then 10 else 0
  let step := transfer s
  let recAt := header + 5 + (step.length : Int)
  let check := minus (s.start + 1) s.start ++ nz (-1) 4 ++ go (step.length + 5)
  let body := check ++ step ++ call (-recAt) ++ ret ++ done s
  let test := charge ++ addF (-7) (2^128 - s.cost) ++ write (-1) (-8) 0 ++
    go (body.length + 5) ++ debit s.cost ++ write (-1) (-8) 0
  if s.metered then test ++ body ++ failure s (pc + header + body.length) panic else body

def panicMessage : Words :=
  lit 375233589013918064796019 ++ call 3 ++ ret ++ alloc ++
    [word (-3) (-1) 0 (16384 + 1)] ++ ap (-1) ++ addA (-2) 1 ++ ret

def layouts (gas : Bool) : List Layout :=
  [⟨gas, false, false⟩, ⟨gas, true, true⟩, ⟨gas, false, false⟩, ⟨gas, true, false⟩]

def before (gas : Bool) : Words :=
  let calls : List Int := if gas then [0,26,52,78] else [0,9,18,27]
  let loops : List Int := if gas then [104,152,208,256] else [36,55,78,97]
  let entries := ((layouts gas).zip (calls.zip loops)).flatMap fun (s,c,l) => invoke s c l
  let bodies := ((layouts gas).zip loops).flatMap fun (s,l) => loop s l 310
  entries ++ bodies ++ (if gas then panicMessage else [])

end ViewCode

namespace ViewCode

/- Variant-zero success carries the original pair of pointers. An
   unmetered entry has no result enum and no implicit parameters. -/
def reuse (gas : Bool) : Words :=
  let preserve := if gas then fp (-6) ++ fp (-5) ++ lit 0 else []
  preserve ++ fp (-4) ++ fp (-3) ++ ret

def after (gas : Bool) : Words := (List.replicate 4 (reuse gas)).flatten

end ViewCode
