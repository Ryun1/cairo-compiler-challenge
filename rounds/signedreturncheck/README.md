# Signed returns across calls

## Scope before capture

Compare contextual at 24b7d3c6c with signedreturn at 0c9651fc5 using
interleaved A B B A release builds. Isolate representative functions from
the annual, mutable log, transitive selection and unrestricted examples
in signedreturn/fixtures.py. Preserve each selected value as well as its
arithmetic consumer. A strict bound may propagate across a private
return only when every branch has been checked and the caller restores
the expected signed value. Verify the original checked arithmetic stays
live where an unrestricted wide return can escape. Include positive and
negative literals and boolean and integer decisions. Inspect complete
Sierra and assembled programs with independent typed frame replay and
checks on machine words. Keep adverse code-size, coverage and implicit
ABI changes visible. No claim about elapsed time, transaction pricing,
proof generation or whole-compiler correctness is intended.

## Results

The seven direct selection programs, seven logging programs and one
annual calculation all use a bounded signed return on the caller's
reachable path. The original helpers remain intact. All seven wide
controls kept exactly the same complete artifact including failure
paths. The 15 changed standalone programs total 2,048 → 1,041 words.

| Actual typed call | Standalone words | Executed instructions | RC |
|---|---:|---:|---:|
| Two selected returns, product below i128 | 89 → 67 | 34 → 27 | 2 → 0 |
| Two selected returns, i128 product | 212 → 66 | 82 → 26 | 12 → 0 |
| Logged value and product below i128 | 104 → 74 | 28 → 22 | 2 → 0 |
| Logged value and i128 product | 228 → 73 | 76 → 21 | 12 → 0 |
| Annual i128 product | 203 → 58 | 71 → 15 | 12 → 0 |

These are standalone word counts and independent interpreter steps from
preloaded typed arguments to the return. The table uses (7, −13, false,
true), (−3, false, 19) and (−17, −65539, 3, −118), respectively.
The unchanged wide controls continue to perform checked additions.
The initial implicit RangeCheck disappears from the optimized callers,
while their ordinary typed parameters and declared result stay identical.

## Verification

* The entry metadata comes from a separate, gas-checked Sierra assembly
  driver. Its CASM matches the CLI. The Python checker verifies parameter
  and result declarations, body boundaries, intrafunction jumps and
  targets in Sierra and the raw call instructions. It compares the
  original and private helper bodies including hints, resolving relocated
  calls and mapping each private callee back to its ordinary counterpart.
* Lean evaluates each candidate image with symbolic data and fixed
  control classes. It checks 46 paths over the 15 images. The decoder
  follows call and return edges, AP and FP reads, writes, padding, signed
  constants and multiplications, and the single allocated log. It checks
  the complete returned frame expressions and log effects. A separate
  theorem covers equality tests against 0, 1 and 2 for every u8 selector,
  reducing the remaining annual cases to class 3. The signed bounds and
  field representation are checked for the selected factors and product.
* The independent word interpreter matched 54,989 changed input pairs,
  including 32,001 annual calculations covering all bands and 7,665
  observable log writes and reads. The seven controls matched 7,665
  more pairs with 1,066 exact panics, reaching both overflow directions.
  Every RC cell, return slot and decision matched the source oracle.
  Malformed arithmetic witnesses failed in 1,901 changed-path trials
  and 152 control trials. There were 22 rejected call reroutes, 15
  detected lost products and 14 wrong log length counterexamples.
* Coverage in the candidate entry and private bodies was 425 of 481
  instructions. The missing 56 are the empty-array exits after the
  checked, unconditional append. This denominator excludes the retained
  ordinary helpers and the unreachable panic subroutines. The Lean checks
  use the complete word lists as inputs but execute only reachable paths.
  They trust the association with source declarations and the decoder's
  correspondence to the Cairo VM. The symbolic interpreter covers this
  closed instruction subset and the one-cell log only. It is separate
  from the finite replay of the prior compiler and the wide controls.

## Reproduction

From the challenge root, run `python3 rounds/signedreturncheck/verify_exits.py`.
Append `--rebuild` with the pinned clean release worktrees, CLIs and matching
dependencies to repeat both interleaved compiler arms. The captures and
rebuilds used Apple M4 Max, macOS 15.3.1, rustc 1.97.1, Python 3.14.6 and
Lean 4.36.0. Both A B B A captures agreed for all 22 programs. Raw inputs,
Sierra text, CASM, words, hints and statement offsets are in images.json.
