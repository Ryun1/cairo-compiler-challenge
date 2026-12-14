# Cross-pass qualification of small settlement programs

Before measurement. Exercise solstice against meridian on new combinations
of staged payment logic. Vary signs, widths, operand order, fee direction,
saturating selection, branch outcomes, overflow position, maximum prices,
observable writes, nonzero opening balances, missing inputs and indexed
batch lengths. Preserve exact panic payloads and the first triggering
operation. Generate independent host results with arbitrary-precision
integers. Separate expected failures from successful results. Reuse the
existing ABBA differential harness with fixed seeds and a same-code
control. This is a distribution of deliberately selected test shapes,
not a sample of deployed contracts. Report adverse resource deltas.

## Completed qualification

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread,
482fea4d1 → 929846111. All 1,024 ABBA groups of 64 checks
completed. The 65,536 programs included 18,017 exact failures.
The independent replay of the compressed records agreed with the
live review.

* Steps fell on 24,133 tests, from 7,247,442 to 6,795,271 in total.
* Estimated gas fell on 28,692, from 818,603,200 to 757,711,850.
* Range checks fell on 18,169. No cases increased in any of the
  three preceding metrics.
* Holes decreased on 18,619 and increased on 7,071 by up to five.
  Seed 1292534 case 62 goes from one hole to six.

The split family contributes 512,303 → 261,565 steps. The line
processing, audit and guard controls kept their resource counters.
These totals are specific to this generated distribution.

Run `python3 rounds/settlements/replay.py` for source regeneration
and archive verification. For new measurements run stress.py
control and stress.py experiment with separate fresh output paths,
using workspace/meridian and workspace/solstice. A first A/A run
caught a generator error in unsigned subtraction. The generator
was corrected before both control and experimental inputs were
frozen. The retained manifest binds the corrected generator.
