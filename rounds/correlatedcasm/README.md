# Independent translation check for correlated reversals

Before measurement. Compare f5e8d02bf615d7dbdc5b911b15cce22f0c5cb2cf
to the correlated-window compiler in workspace/correlated. When a
reservation is undone and rebooked, sharing the exact SSA operand is
essential. There is only one unknown byte that can have been reserved
and later undone. An unrelated byte of the same type could erase more
than was reserved or fail to restore a peak. Both can mask a fault.

Check both directions of arithmetic on signed and unsigned balances.
Include interleaved service fees, two independent amounts, repeated
scales, endpoint boundaries, near misses, distinct and shared panic
handlers, observable writes, live prefixes and long windows around the
32-update limit. Expected benefit is reduction of checks and encoded
words. Preserve any increases on success or fault.

Bind original argument identities to the candidate's Sierra expressions
and symbolic assembled words. Independently establish the source cut
condition by direct affine substitution. Reject swapped variables, bad
branches and changed immediates. Compare observed panic payloads and
effects with a host oracle that stops at the first failing update.
The separate numerical certificate in correlationcheck does not supply
the expected answers here. Use pinned A B B A generation, with no timing
or end-to-end proof claim.

## Findings

Candidate f23f9cc70fdbdd4ecb5fc77302541bb16705e81d. The clearest new
benefit appears when other movements intervene between a reservation
and its reversal. For example, consider these seven sequential updates.

```cairo
base + a + b - a + 42 - b + a + b
```

Here `a` and `b` each widen a different u8 input. The update amounts
relative to the opening balance are `a`, `a+b`, `b`, `b+42`, `42`,
`42+a` and `42+a+b`. Every one is between zero and the final amount.
For a signed balance the only possible first fault is positive overflow
on a credit. The assembler can check the result of one addition.
Changing the final credit of `b` to another credit of `a` breaks the
argument. With a zero `a` and large `b`, the final amount can be much
smaller than a previous one. This control retained its checks.

| Method | Success steps | Success RC writes | First rejection steps | Body words |
|---|---:|---:|---:|---:|
| i16 fee | 39 → 14 | 10 → 2 | 22 → 22 | 225 → 52 |
| u16 complementary debit | 26 → 11 | 5 → 1 | 22 → 21 | 105 → 31 |
| i128 fee | 29 → 12 | 5 → 1 | 22 → 22 | 210 → 49 |
| u128 fee | 24 → 11 | 5 → 1 | 22 → 21 | 99 → 31 |
| i128 five updates with shared credit handler | 20 → 12 | 3 → 1 | 23 → 23 | 110 → 45 |
| i128 distinct first credit handler | 23 → 23 | 4 → 4 | 22 → 22 | 145 → 145 |

The `shared` and `different` methods have identical arithmetic and
differ only in the first credit label. Their typed parameters and
failure semantics were checked on both images. In all 216 methods,
51,464 sampled inputs agreed with a host oracle on the first observable
failure, success value and logged writes. Of these, 1,504 cases had
an in-range final mathematical total after a failing prefix.

| Population in the 48 changed methods | Inputs | Shorter | Steps | RC writes |
|---|---:|---:|---:|---:|
| Success | 6,935 | 6,935 | 184,998 → 87,289 | 39,045 → 9,761 |
| Fault | 12,001 | 7,741 | 310,956 → 258,761 | 25,069 → 12,001 |

No measured row used more steps or range checks. Total assembled
module size including handlers was 22,112 → 17,833 words. The changed
method bodies accounted for 6,273 → 1,994 words. Boundary sampling
overrepresents errors. Counts are from the independent interpreter
of emitted instructions with gas metering disabled. These are synthetic
accounting examples, with no production traffic or wall-time weighting.

## Misses and controls

The other 168 methods retain the same words and hints modulo relocation
of calls to identical panic helpers. This includes both necessary
fallbacks and missed opportunities.

- `base + a - a + a` and its debit mirror already had one check on the
  prior compiler. The same observation applies to the 31-term immediate
  reversal test. There is no additional benefit on those examples.
- `base + a + 1 - a + 255` is arithmetically safe to check as one
  positive offset of 256, yet the i128 program retains three checks.
  Reducing the last credit to 254 would invalidate the shortcut when
  `a = 255`.
- The 31, 32 and 33-update tests each include immediate reversals and
  a second set with non-adjacent reversals. Earlier compiler passes
  have already changed some of these schedules. Several signed programs
  retain three checks even though a terminal comparison suffices
  mathematically. The 33-update tests exceed the source search window.
- Divergent labels, a logged or returned first update and copies of
  different variables with identical types did not grant a new
  opportunity to collapse observable failures.

## Independent assurance

`Cuts.lean` reconstructs two affine forms independently at every
source cut, one for the prefix and one for the remaining suffix.
It bounds each coefficient against the domain of that particular
operand. At fixed inputs the exact movement itself is a lower bound.
Substituting that bound preserves observable evaluation and allows
the original Crest failure-direction theorem to be applied. This
does not assume the compiler computed the same incremental bounds.

`inspect_cuts.py` separately binds the numeric Sierra arguments and
tracks SSA identity, narrow types, multiplication, bounded arithmetic,
widening and the checked result. A narrowing cast can implement a
checked arithmetic boundary, so the reported Sierra counts include
downcasts as well as overflow libfuncs. Lean checks the reconstructed
expressions for all byte parameters and opening states at all 48
changed methods. It establishes representability at each arithmetic
node and agreement with the direction and class of the source failure.

`word_receipts.py` checks assembly by reducing a restricted interpreter
in Lean. The candidate words, relative targets, constants and shared
panic stubs remain unmodified. It checks the guard probes, RC address
sequence, affine writes, returned cursor, exact success value, panic
frame and message. Comparisons are validated on both outcomes and on
both signed fault directions, including unreachable directions.
The kernel replayed 72 signed paths and 48 unsigned paths.

The negative checks rejected 48 changed thresholds, 48 wrong panic
messages, 24 changed offsets and 24 changed multipliers. Changing a
single reversal to the other u8 variable broke the prefix condition in
24 cases. In the other 24, the new schedule still satisfied that
condition but required a different affine result. The typed comparison
rejected all 48 exchanges. Of 4,360 trial changes to branch witnesses,
all failed an RC constraint. The 1,760 nonbinary replays were accepted
and retained the observed result and RC values.

The extraction from typed source templates, numeric Sierra parser, map
from hint metadata and correspondence of the restricted interpreter
to the VM are trusted. The proofs apply to the selected translations.
A compiler-wide theorem, full VM specification and gas equivalence
remain outside this check. Unchanged controls and the older images
are covered by concrete replay.

## Reproduce

Apple M4 Max with macOS 15.3.1, Python 3.14.6 and Lean 4.36.0. From the
challenge root, all but the last command use committed images offline.

```sh
python3 rounds/correlatedcasm/transactions.py
python3 rounds/correlatedcasm/inspect_cuts.py
python3 rounds/correlatedcasm/word_receipts.py
python3 rounds/correlatedcasm/challenge.py
# With pinned compiler trees and corresponding release dependencies
python3 rounds/correlatedcasm/artifacts.py
```
