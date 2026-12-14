# Bound idiomatic for loops with a decreasing integer range

Before measurement. Start from eeba8580c. Extend arithmetic region
planning to a standard integer iterator. For a valid Sierra IntRange
with endpoints in a w-bit integer domain, the initial difference is
between zero and 2^w - 1, even across zero. Every successful pop
strictly decreases the difference. Reversed input is normalized by
the core constructor to an empty range. Permit one additional visit
including every operation before a failing pop. Accept only a unique
tail call receiving the exact remaining range at the original slot
and the precise core operation. Never assume the length of an array
or a user-provided iterator fits an integer. The existing checked
counter rule used for snapshot advancement remains distinct.

Cover signed and unsigned ranges, empty and reversed intervals, both
extremes, sums and adjustments, indexed reads and their panic behavior,
and controls with oversize domains, observable prefixes, arbitrary
iterators and live input values. Compare emitted code, exact outcomes,
resource counters, a same-code control and repeated ABBA trials.
Prove the length and prefix bound in Lean, tying it to Charges.bounded.
Reject any optimization relying on wrapping source arithmetic.

## Measurements

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread. Release
eeba8580c to fca6bb064. A/A matched. Two ABBA trials match exactly.
Of 249 focused cases, 96 improve steps, gas and checks, 20 regress
and 133 match. The 256-record net case goes from 12,719 to 8,138
steps, 2,044 to 518 range checks and 1,414,880 to 849,960 gas.
One record goes from 83 to 92 steps, four to eight checks and
8,480 to 9,660 gas. Holes match. All 1,148 cases from the nine
previous suites and 738 core tests have identical counters.

The separate batchcheck VM experiment excludes Cairo input creation.
With 4,096 records and two totals it measured 184,334 to 110,633
steps and 32,764 to 8,198 checks. All 3,750 typed calls matched,
including failure payloads. Short inputs can still regress.

Run `python3 rounds/rangefor/review.py` from the challenge root to
check the Lean results, source regeneration, common counters and
paired trials. For a new comparison run fixtures.py twice with
NEW.json --baseline charges --candidate rangefor and once with
charges on both arms. Repeat the paired trials with SUITES from
batchcheck/reductions.py, adding --application for language, and
use flow/core.py for corelib. Use locked release CLIs, including
cairo-test, cairo-compile and sierra-compile. The 38 compiler
tests, 125 lowering tests, scoped lint and format passed.
Applying range.patch to eeba8580c in a fresh index produced tree
9c19c1ab2834b96fa037036b82c12d92d96b8e8d. The Lean proofs concern
the arithmetic transition, visit count and prefix bounds, assuming
the recognized core calls and their stated constraint semantics.
