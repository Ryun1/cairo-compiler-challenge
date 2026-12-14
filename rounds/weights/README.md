# Normalize the proved field recurrence

Before measurement. The private loop proof in eeba8580c rejects
excessive prefixes even for exact cancellation. After that independent
proof succeeds, all updates are field operations with one observer
at the back edge. Repeated occurrences of the exact same SSA source
may cancel or be replaced by a weighted update. Collect signed
coefficients, require a nonincreasing cost, keep one term at its
original site and omit the other arithmetic. Leave calls, bounds
checks, logging and first-failure order unchanged. Even a partially
executed visit ending in a panic must preserve the external trace.
Never use a coefficient to establish the original no-overflow premise.
Only introduce a multiplication for targets permitting it. Check the
coefficient vector independently before emitting it.

Compare to the existing chain implementation over repeated and distinct
values, multiple totals, full cancellation, disabled targets, observable
prefixes and panic after a partial update. Replay the same public inputs
as batchcheck, and include wide and fallible controls in compiler tests.
Check the linear combination identity in Lean and input outcomes using
the independent VM. Measure code size as well as dynamic costs.

## Measurements

Release eeba8580c to fe1f47b90, Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. Same-code control and two matching
ABBA trials. Steps and gas improve on 36 of 187 focused cases.
All other counters match. The maximal 256-row case goes from
9,270 to 6,720 steps, and 945,030 to 690,030 estimated gas.
Both runs use 259 range checks and one memory hole. All 1,148
earlier cases and 738 core tests retain identical counters.

In the separate batchcheck VM replay, 888 of 3,750 typed calls
used fewer steps, none more. Removing unused fields increased
memory holes in 666 calls. At 4,096 rows and sixteen updates per
row, steps dropped from 131,098 to 69,673, gas from 13,396,630
to 7,254,130 and holes rose from 4,097 to 8,192. The whole module
went from 3,213 to 3,179 assembled words. This is a direct VM
measurement on a repeated-term test, without a prover measurement.

Run `python3 rounds/weights/review.py` from the challenge root
for exact fixture regeneration, A/A and ABBA checks, shared counters
and the Lean coefficient identity. Follow rangefor's reproduction
instructions with workspace/weights as candidate. Use batchcheck
for typed inputs and weightcheck for individual emitted recurrences.
The algebra assumes the original safety and observation proof. It
does not establish those obligations from coefficient values.
The 164 compiler and lowering tests, format and lint passed. Applying
weights.patch to eeba8580c in a fresh index reproduced tree
708997be4da1a44b9e1134ff0397d1d61941a320.
