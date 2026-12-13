# Reprice the same signed and unsigned comparison schedules

Before measurement. Compare e1f000cd8b1596549363ee538b703059bd1eb65e and
f5e8d02bf615d7dbdc5b911b15cce22f0c5cb2cf. Some mixed updates now compile
to a folded offset, a scaled correction or an exact cancellation.
The central obligation is stronger than equality at the final return.
Check the exact typed expression used at each retained check and its
representability, and verify each possible first failure and payload.
The existing partition and handler evidence must remain valid. Verify
when narrow operands differ despite coincident runtime values and when
some would-be changes require an invalid intermediate.

Revisit the 160 archived methods and the 4,890 prior slower rejections
with identical cases. Compare each rejection individually against both
the version with separate checks and the first mixed scheduler. Include
new identity and cancellation probes, signed field encodings, correction
products, AP assignments, extreme limits and controls. Count dynamic
instructions, RC writes and method sizes. Preserve any larger costs.
Use release A B B A captures, independent Sierra and word checks and
kernel-checked symbolic probes where feasible. No timing or prover claim.

## What changed

In `window31_i128`, an opening balance is updated by 16 credits of 255
interleaved with 15 debits of the **same** unsigned byte. The original
checked schedule takes 146 steps. Keeping the last check but constructing
each subtotal in order takes 41. Forming `4080 - 15*a` and checking the
result once takes 13. The subtotal is always in [255, 4080]. The prefix
obligation also matters. For instance, reducing a 254 credit by an
arbitrary byte can drop below the opening balance, so the `falsepeak`
cases still check both of those early updates.

| Method | Successful steps | Successful RC writes | Rejection at first update | Body words |
|---|---:|---:|---:|---:|
| i128 repeated debit | 17 → 13 | 1 → 1 | 27 → 23 | 57 → 51 |
| i128 two cancelling pairs and offsets (`both`) | 16 → 11 | 1 → 1 | 26 → 21 | 55 → 48 |
| i128 distinct debits and credits (`dual`) | 20 → 18 | 2 → 2 | 24 → 23 | 96 → 92 |
| i128 alternating 31 updates | 41 → 13 | 1 → 1 | 51 → 23 | 93 → 51 |
| i128 alternating 65 updates | 89 → 33 | 5 → 5 | 52 → 24 | 302 → 218 |
| u128 alternating 65 updates | 84 → 28 | 5 → 5 | 52 → 24 | 191 → 107 |
| u128 near miss (`falsepeak`) | 21 → 19 | 3 → 3 | 22 → 22 | 74 → 70 |

A and B in this table are e1f000cd8 and f5e8d02bf. The 146-step example
and the original comparison below refer to the separate b12253478
baseline in [crestcheck](../crestcheck/README.md).

All 55,283 sampled inputs agreed on values, tags, panic strings and
observable writes. There were 3,756 rejections with in-range final
mathematical totals. Changing a nonzero hint to the field value −1
preserved all 2,416 tested traces. The 4,816 single branch inversions
failed a range check. No sampled execution took more instructions or
range checks than e1f000cd8. Full module size includes shared helpers.

| Population | Inputs | Shorter | Steps A | Steps B | RC writes on each arm |
|---|---:|---:|---:|---:|---:|
| Prior successes | 11,191 | 6,317 | 265,923 | 227,932 | 39,274 |
| Prior faults | 16,932 | 11,640 | 576,336 | 422,754 | 27,540 |
| Additional successes | 7,804 | 7,804 | 138,754 | 115,058 | 14,222 |
| Additional faults | 19,356 | 18,332 | 515,078 | 453,362 | 24,913 |

In the 160 original methods, total words across modules fell from 15,361
to 14,353. The 64 additional methods went from 3,689 to 3,425. Each
population deliberately oversamples boundary cases. These are decoded
instruction counts on pinned generated programs, with no timing or
production workload weighting.

### Residual cost compared with b12253478

Previously 4,890 rejections incurred extra steps against the separate
checks. Replaying the same rows individually across all three images,
2,872 now tie or improve upon the separate checks. Of the other 2,018,
1,604 still cost one extra step and 414 cost two. No new slower faults
appeared. Aggregate excess over the original schedule among slower
faults fell from 30,674 to 2,432 steps. Computing the subtotal before
the first error can still be a disadvantage.

## Assurance boundary

- Release A B B A capture compares numeric Sierra, CASM and assembled
  words, then binds public labels and argument/result shapes. All eight
  original A modules match the archived e1f000cd8 evidence exactly.
- `typed.py` follows each changed method's straight success spine in
  numeric Sierra. It consumes SSA inputs, checks the cursor and running
  balance at every guard, reconstructs each expression from typed
  copies, constants, widening casts and bounded arithmetic, and
  interpolates the source's affine function independently at three
  points. It checks the declared operands and the actual BoundedInt
  intervals. There were 212 check sites across 144 changed methods.
  Of those sites, 156 use new trees and 32 have strictly tighter
  intervals. The other 80 methods have identical words and hints
  after normalizing relative calls to identical panic stubs. Exchanging
  two independent variables was rejected in 56 methods. The remaining
  88 rejected an incorrect singleton constant or one of its type uses.
- Lean's kernel checked all 424 extracted trees against 212 source
  segments. `Affine.lean` proves correctness of the coefficient
  interpretation and conservative ranges by induction. For arbitrary
  byte parameters, opening balances and valid incoming states, each
  accepted tree stays inside the allowed nonnegative interval at every
  node, reaches the required affine result and preserves the handler
  class and direction of any failure. This proof uses the earlier
  independent checks on every source cut. `same` uses the same custom
  handler for both credits. Distinct payloads remain controls.
- `walk.py` instantiates the signed and unsigned word models from
  crestcheck. It extends the unsigned dispatcher with the signed
  model's FP-times-immediate instruction and checks its operand and
  result using the same `Resolve.exactScale` theorem. Every proof
  references a suffix of unchanged words, including the original
  relative branches, calls and shared panic helper. Expectations come
  directly from the source coefficients and byte-parameter positions.
  The observable state includes comparisons, RC addresses and values,
  returned cursor, success result, panic tag, span and exact message.
  Lean replayed 284 signed and 178 unsigned symbolic paths through the
  candidate methods. This includes success and either available fault
  direction at each guard, even if the input types rule that direction
  out. The independent mutation checks detected 144 changed comparison
  thresholds and 144 changed words (56 multipliers and 88 constants).

This is translation validation of the exhibited programs. The source
and Sierra decoders, hint metadata binding, selection of the candidate
partition, and correspondence of the restricted word interpreter with
the VM are trusted. The mathematical obligations are checked by Lean
4.36 with warnings as errors and an axiom allowlist. Only observed
instruction classes are modeled. The two earlier CASM versions and
unchanged controls have concrete replay here. Where two checks use
identical error handlers, their source indices are oracle classifications.

## Reproduce

The capture machine was an Apple M4 Max, macOS 15.3.1, Python 3.14.6.
From the challenge root, run the following commands. All except the
last consume committed images without needing compiler worktrees.

```sh
python3 rounds/rebalancecheck/costs.py
python3 rounds/rebalancecheck/typed.py
python3 rounds/rebalancecheck/certify.py
python3 rounds/rebalancecheck/walk.py
python3 rounds/rebalancecheck/mutations.py
# Rebuild from the two pinned release checkouts and compare against the archive
python3 rounds/rebalancecheck/capture_cost.py
```
