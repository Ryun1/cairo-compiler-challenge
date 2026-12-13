# Independent word replay for grouped widening reductions

## Hypothesis before measurement

Use only the pinned images from the blocks round at compiler 9811ed653.
Interpret actual CASM words from the ABI entry, including helper frames,
typed results and panic payloads. Compare each complete or partial group
with a scalar model of input cursor, exact sum, gas, range checks and
stopping position. Exercise all ten unsigned widening pairs at scalar,
8 and 16 widths. Treat comparison hints as untrusted and distinguish
an impossible constraint set from an invalid canonical hint. Probe both
sides of every debit, empty and short groups, rejected bounds, later
overflow, malformed entries, pointer movement and edited paths. Preserve
the initial evidence and report any compiler failures. Account for
admission overhead and code growth elsewhere. This checks semantics,
not prover throughput or a whole-compiler proof.

## Results

No incorrect sum, cursor, application panic, gas decision or RC value
was observed within the tested typed interface. The cost of admission
changes materially. In particular **one more element can make the
same gas budget sufficient**.

Run `python3 rounds/chunkcheck/check.py` from the challenge root. The
script uses Python 3.14 and Lean 4.36. It reads the original
[images](../blocks/images.json) and checks both the interleaved
capture hashes and [per-image counts](counts.json). No compiler
checkout, generated template, debug information or runtime library
is required by this replay.

| Gate | Observed |
|---|---:|
| Complete function invocations from PC 0 | 22,270 |
| Successful, application panic, insufficient gas | 12,510 / 2,520 / 7,240 |
| Complete groups / partial handoffs including empty | 25,710 / 6,660 |
| Checked input reads / RC cells | 748,160 / 957,808 |
| Distinct instructions reached across the images | 6,594 / 7,692 |
| Distinct inserted group instructions reached | 1,140 / 1,140 |
| Runs with nonbinary true flags | 2,640 |
| Rejected branch flips / malformed split witnesses | 8,900 / 900 |
| Reachable debit cut points checked at −1, exact and +1 | 1,220 |
| Independent hot threshold probes | 5,580 |

Each of the 1,460 added words was incremented individually with the
other words held fixed. 220 edits were rejected during decoding, 900
violated execution or observation invariants and 340 changed an outcome.
Further tests detected 240 altered load offsets and 40 jumps redirected
to valid headers. Twenty coherent changes to both debit immediates and
the corresponding hint still returned the correct sum. The changed gas
and RC sequence exposed every one.

## Admission

Let a nonempty hot path have one successful first addition followed by
`q*k + r` remaining words, with `r < k` and `k` equal to 8 or 16.
The debit for a group attempt is `D = 1440 + 200*k`. The last attempted
group has too few words, including the exact multiple case with zero
remaining. It returns `200*k` only after the whole debit was affordable.
The scalar suffix consumes 1270 net per element, then makes one more
withdrawal to observe exhaustion.

| Accumulator | Initial net debit B | Scalar entry S |
|---|---:|---:|
| Unsigned below 128 bits | 3220 | 1410 |
| u128 | 2850 | 1510 |

The minimum initial gas **for these functions on this path** is
`B + q*D + max(D, 1440 + 1270*r + S)`. The ungrouped path needs
`B + 1270*(q*k+r) + S`. Empty, cold and overflowing inputs use
different paths. A separate caller may perform its own gas accounting.

[Funding.lean](Funding.lean) proves both formulas for the supplied
sequence of debits and credits, independently of trace length. It also
proves the change in the threshold when crossing from 16q+16 to 16q+17
elements on two valid hot paths at width 16. The requirement falls by
12,620 below u128 and 12,720 for u128. With u8 inputs, u16 accumulator,
zero seed and ones, lengths 16 and 17 respectively require 25,120 and
12,500. Length 1 requires 7,860 grouped versus 4,630 scalar. Fifty
attempted cut points could never be the first failure because an earlier
prepayment already covered them.

## Boundary and trust

* [machine.py](machine.py) decodes a closed subset of actual words and
  parsed hint operands into a sparse, write-once machine. It models
  segmented addresses, field arithmetic, call and return frames,
  backward deduction, conditional jumps and panic allocations. It
  checks state at each debit, the exact input order and terminal span,
  every RC address and value, both return layouts and the panic payload.
  The trace monitor can reject an edit even when the VM might run it.
* [reference.py](reference.py) computes source results and stopping
  positions, plus an independent operational model of the observed
  pricing and canonical RC witnesses. It does not read words or hints.
  Debit constants are observations, not a derivation of Sierra pricing.
  The funding theorem is conditional on this schedule. Correctness of
  the Python interpreter or its correspondence with Cairo VM is not
  formally proved.
* Tests replace true flags with 2, the largest field element and
  varying seeded nonzero values. They invert choices individually
  and perturb each split limb both independently and with a compensating
  change. The universal proof for grouped pop decisions is in
  [Chunks.lean](../blocks/Chunks.lean), with separate proofs of
  [casts](../sumproof/Casts.lean) and [gas](../tailproof/Meter.lean).
  The replay samples witnesses and assumes fresh panic segments.
* The ABI requires correctly typed elements and usable memory. In a
  deliberate negative control the word machine accepts an element
  one past the input type's maximum, as does the scalar version.
  A raw span load does not revalidate its declared type. Reversed
  endpoints did not reach a grouped load in the sparse probes.
  The 120 sparse probes stop before the second read at lengths
  2³²−1 and 2⁶⁴−1. They test arithmetic only.
* The canonical address hint evaluates `cursor + k` even before a
  failing pop. On a host with 64-bit offsets, `end + k < 2^64` is a
  sufficient condition, proved in the address lemma. Artificial offsets
  at and just beyond that boundary distinguish the two implementations.
  No assertion is made that such a segment could actually be allocated.
  The runner's address comparisons use the operand evaluation in
  `crates/cairo-lang-casm-run/src/lib.rs` at compiler 9811ed653.
  Ordinary executions must also have representable stack, RC and gas
  values. Unsupported opcodes, untyped callers, unavailable memory and
  network or proving costs are outside this gate.
