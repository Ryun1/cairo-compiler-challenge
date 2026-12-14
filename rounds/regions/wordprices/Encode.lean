-- Instruction encoding builds on the reviewed two-limb split.
namespace Product.Encode
open Region Word.Encode

-- Each private operation writes one AP cell. The operand registers
-- are either untouched parameters in FP or earlier AP cells.
def arithmetic (arity used : Nat) (r : Row) : Int :=
  let (mul,x,y) := r
  let flags := assertEq + advance + (if mul then 2^6 else addFlag)
    + (if x < arity then 2 else 0) + (if y < arity then 8 else 16)
  instruction 0 (Word.Encode.operand arity used 0 x)
    (Word.Encode.operand arity used 0 y) flags

def prefixCode (arity used : Nat) : Program → Words
  | [] => []
  | r::rs => arithmetic arity used r :: prefixCode arity (used+1) rs

-- A source schedule and the decoded arithmetic need not evaluate
-- independent terms in the same order. Require a proof of the actual
-- polynomial equality in addition to legal references and no wrapping.
theorem corresponds (xs limits : List Nat) (src code : Program)
    (within_limits : within xs limits)
    (sources : accepts limits src) (decoded : accepts limits code)
    (identity : result (natural xs src) = result (natural xs code))
    (hi lo : Nat) :
    Product.source xs src = some (natural xs src) ∧
    (Word.LowSplit (result (field xs code)) hi lo ↔
     hi = result (natural xs src) / R ∧ lo = result (natural xs src) % R) := by
  refine ⟨(prefixes xs limits src within_limits sources).1, ?_⟩
  rw [identity]
  exact export_exact xs limits code within_limits decoded hi lo

#print axioms Product.Encode.corresponds
end Product.Encode

namespace Product.Encode
open Region Word.Encode

-- The u128s_from_felt252 constraint code is identical to the reviewed
-- split except for the final branch target. Small values return a zero
-- high limb. Large values return the low and high RC cells in ABI order.
def bytecode (n : Nat) (rows : Program) : Words :=
  let ptr := -((n+3 : Nat) : Int)
  let step := imm 0 ptr (assertEq+advance+addFlag+2)
  let split := splitWords true ptr
  prefixCode n n rows ++ split.take 18 ++ jnz (-2) 15 ++ split.drop 20 ++
  step 1 ++ pushConst 0 ++ [push (-9)] ++ pushConst 0 ++ [ret] ++
  step 3 ++ pushConst 0 ++ [push (-3),push (-5),ret]

def sites (count : Nat) : List (Nat × Nat) := [(count,1),(count+2,1)]
def recipe : List String := Word.Encode.hints.take 2

end Product.Encode
