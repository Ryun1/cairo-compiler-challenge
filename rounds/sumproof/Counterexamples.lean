namespace Checked.Reduction

-- Either of the two success checks alone would accept an out-of-range value.
theorem both_guards :
    (P-1+(W-cap))%P < W ∧ ¬hit cap (P-1) ∧ cap<W ∧ ¬hit cap cap := by
  unfold hit
  decide +kernel

-- On failure, removing only x != W-1 admits a spurious failure for
-- value zero, even with all other RC accesses present.
theorem split_guard :
    let x := W-1
    let y := B cap-A
    x<W ∧ y<W ∧ (y+(W-B cap))%P<W ∧
    ((((x*A)%P+y)%P)+cap)%P=0 ∧ ¬miss cap 0 x y := by
  dsimp only
  unfold B miss
  decide +kernel

-- At the maximal high limb, accepting y=1 would wrap P to zero.
theorem max_word :
    ((A*W)%P+1)%P=0 ∧ ¬overflow 0 A 1 ∧ overflow (P-1) A 0 := by
  unfold overflow
  decide +kernel

-- A valid span need not be postulated to have a u32 length in order
-- for the field arithmetic to work. A direct u64 check is sufficient.
theorem length_edges :
    hit cap (2^32) ∧ hit cap (cap-1) ∧ ¬hit cap cap ∧
    distance 1 0=P-1 ∧ ¬hit cap (distance 1 0) ∧
    distance (P-1) 1=2 := by
  unfold hit distance
  decide +kernel

theorem first_failing_case :
    estimate 0 (2^32+1) (2^32)=cap-1 ∧
    estimate 1 (2^32+1) (2^32)=cap ∧
    estimate 0 (2^32+2) (2^32)≥cap ∧
    estimate (cap-1) 0 (2^32)<cap ∧ estimate (cap-1) 1 (2^32)≥cap := by
  unfold estimate
  decide +kernel

-- Failed worst-case checks need the original checked loop. Both a
-- safe input and an overflowing input can have the same failed bound.
theorem fallback :
    estimate (cap-1) 1 (2^32)≥cap ∧
    source cap (cap-1) [0]=some (cap-1) ∧ source cap (cap-1) [1]=none := by
  unfold estimate
  decide +kernel

-- The raw modular distance cannot count pops for stride two.
theorem stride :
    distance 0 1 = 1 ∧ (0+2)%P≠1 ∧ (((P+1)/2)*2)%P=1 := by
  unfold distance
  decide +kernel

-- The maximum summand fits a u128. A copies of that maximum plus
-- one more legal term reach P. This is an arithmetic obstruction
-- if the independent length bound is removed.
theorem huge :
    A+1<W ∧ A>cap ∧ A*(W-1)+(A+1)=P ∧
    (A*(W-1)+(A+1))%P=0 := by
  decide +kernel

-- A malformed final input can hide an earlier overflow through
-- modular cancellation, even with a correctly checked first add.
theorem malformed :
    source W 1 [0,W-1,P-W]=none ∧ final W 1 [0,W-1,P-W]=some 0 ∧ P-W≥W := by
  decide +kernel

-- A signed add followed by cancellation can mask a failing prefix.
theorem signed :
    (127 : Int)+1 > 127 ∧ (127 : Int)+1+(-1) = 127 := by
  decide +kernel

-- Useful check on the widened model. Replacing elem-1 with elem-2
-- admits the final overflow shown here.
theorem off_by_one :
    65535-254+(256-2)<65536 ∧ 65535-254+(256-1)=65536 ∧
    source 65536 (65535-254) [255]=none := by
  decide +kernel

#print axioms both_guards
#print axioms split_guard
#print axioms max_word
#print axioms malformed
end Checked.Reduction
