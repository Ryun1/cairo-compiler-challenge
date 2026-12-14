# Verify the full-size product quotient in two contracts

Before capture. The integrated [Staking](../releaseproof) class
contains an additional 214-word arithmetic helper reached independently
of its weighting method. The earlier [Pool](../regions/fullratio)
fixture appears to emit the same algorithm at a different PC.
Test the integrated release of both. Bind the complete function,
its panic helper, actual division references, widths, selectors,
call edges, AP/FP layout and hint choices to a direct arithmetic
proof. Check for relocation effects and branch or ABI drift.

The intended source contract is an exact floor product quotient of
three u128 inputs, returning Some for a quotient fitting u128,
None for arithmetic overflow and a division-by-zero panic when
the denominator vanishes. Use no assumption that the original
product fits a field cell. Distinguish a proof of this arithmetic
kernel from proof of a surrounding public operation or of the
external VM or AIR. Retain failures, undeclared cases and the
boundaries of the abstract machine. No new performance claim.

## Reproduce from the challenge root

```sh
python3 rounds/fullquotient/prove_full.py
python3 rounds/fullquotient/replay_full.py
```

The first command requires Lean 4.36.0. Add `--selectors` with
PyCryptodome installed to independently recompute all six name hashes.
Use `--emit /tmp/Bindings.lean` with a fresh path to inspect the
exact generated statement without checking it. The reviewed module
has SHA-256 `d5ae014e452b7a81fab4297bf2720318dc7a6af394aca4646e58a2b1e7e72f1d`.
The second command needs only Python.

The Staking image is from the [integrated release](../releaseproof).
[Pool](pool.json.gz) uses the same sidecar and compiler dependencies
at `c8dca1b63e233152403504109340fd9989e9f4c2`, with a different
selected contract. Two fresh exports agreed. With the installed
release libraries and clean benchmark checkouts required by
[the first export](../releaseproof/README.md), reproduce this
capture using `python3 rounds/fullquotient/pool.py /tmp/fresh-pool.json.gz`.
This also checks the new class against the archived content.

## Scope of the result

| Class | Class words | Function | Entry PC | Arithmetic and panic words | Hints |
|---|---:|---:|---:|---:|---:|
| Staking | 71,379 | 396 | 70,090 | 226 | 16 |
| Pool | 39,165 | 180 | 35,255 | 226 | 16 |
| [Earlier Pool control](../regions/fullratio) | 39,218 | 180 | 35,308 | 226 | 16 |

The class hash changed between Pool builds. [Relocate](Relocate.lean)
checks both relative calls before normalizing just their displacements.
Both integrated helpers and the isolated control give the same 214-word
body and two panic helpers of five and seven words after normalization.
Python additionally compares the hint records relative to each segment.
The earlier capture is a relocation control only.

The two `entire` theorems each bind the actual words, hints, full
arithmetic frame and typed route headers to
[Certified](Scope214.lean). Staking has paths from `update_rewards`
and `update_rewards_from_attestation_contract`. Pool has paths from
`claim_rewards`, `pool_member_info_v1`, `get_pool_member_info_v1`
and `update_rewards_from_staking_contract`. This establishes static call
edges. Feasibility of callers, storage, transactions and public input
validation lie outside this arithmetic proof.

For arbitrary unsigned 128-bit x, y and d, the returned value is
`Some(⌊x·y/d⌋)` if the quotient fits, `None` on overflow, and an
exact `Division by 0` panic at d = 0. The four-cell return frame has
the next range-check pointer and tagged value or panic span. AP
advances by 41. The following table gives the exact range-check
count and the primary concrete test count **per placement**.

| Path | RC | Cases |
|---|---:|---:|
| Zero denominator | 0 | 36 |
| Short divisor, high digit rejects | 10 | 122 |
| Short divisor, successful | 15 | 87 |
| Short divisor, final overflow | 17 | 77 |
| Long divisor, successful | 16 | 351 |
| Long divisor, final overflow | 18 | 191 |

[Digits214](Digits214.lean) and [Exact214](Exact214.lean) use base
2⁶⁴ decomposition to avoid ever assuming the original product fits
the field. The arithmetic policy uses unbounded multiplication. A
short divisor is below 2⁶⁴. Each small division or split division
is linked to a checked instruction window. The latter may use
either valid proof of the bound when both quotient and divisor fit
96 bits. The theorem gives equality of the outcome and RC count
for every accepted arithmetic witness and the intended witness.
It retains the [settlement](../settleproof) interpreter assumptions
including fresh allocations, trusted instruction and builtin models,
and the manually specified correspondence between the arithmetic
tree and plain integer source policy. JSON extraction, Sierra
types, signature interpretation and selector mapping are trusted.
No external VM or AIR refinement theorem is assumed as a result.

## Negative checks and calibration

The first interpreter attempt rejected PC 35,387 in Pool. The
full-size split division carries an additional TestLessThan record
at PC+6. [Engine](Engine.lean) now requires it to equal the decoded
inner comparison, counts it exactly once and rejects altered bounds.
The kernel verified 28 targeted negative statements across the two
images, including four changes to those embedded comparisons.
Separate executable checks rejected all 904 single-bit changes
(bits 0 and 63 per word) and 32 omitted hints.

The independent Python interpreter first disagreed on the ordered
RC tape at x = y = 0 and d = 2⁶⁴. The host oracle had assumed both
division plans put the remainder first. The long plan writes the
quotient first, the short plan writes it after remainder and gap.
The corrected oracle agrees at all 1,728 calls including 388 with
nonzero denominator and a product at least the field modulus.
It checks canonical and noncanonical true flags. Across both images,
39,010 forged witness changes failed. There were 316 denominator-one
lifts identical in memory and 1,062 valid alternate split choices,
each checked against the alternate RC tape. Ordinary hints exercised
138 of 149 instructions per placement. Alternate valid hints reached
two more. The remaining nine are checks for unreachable high-limb
endpoints at three narrowing sites, all included in the symbolic tree.
