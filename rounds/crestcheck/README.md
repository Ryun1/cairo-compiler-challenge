# Which mixed updates are safe to check together?

Before measurement. Compare b1225347895b106c6d332ff5c2106d363cddc665
with e1f000cd8b1596549363ee538b703059bd1eb65e. The isolated cost target is
the number of arithmetic checks in a mixed sequence of bounded credits,
debits and adjustments. The decision must preserve the first observable
failure (including payload and all earlier effects) for the original
ordered sequence. An arithmetic total that fits after an earlier failed
prefix is a counterexample to using only the total.

Use independent typed sources and host arithmetic on every prefix, test
both ends of every relevant threshold, replay actual assembled words and
witnesses and test adversarial changes to schedules. Examine signed and
unsigned paths, exact and missed boundaries, repeated operands and live
intermediate values. Bind to both pinned release CLIs. If the older
assembler libraries are unavailable, require byte-for-byte agreement
of the unchanged backend with both CLIs before accepting assembled code.
Record slower failures and larger outputs independently from successes.
No end-to-end prover or universal gas-equivalence claim.

## Result

The cost saving extends to changing directions, including sequences
whose overall sign depends on the input. In the six-term `dual`
case, two checks remain. The first can overflow high even when the
final result is in range. The second can fail low. When the first and
last credits have distinct custom messages both checks also remain.
The otherwise identical `same` case fuses when both use `first`.

| Method | Successful steps | Successful range checks | First-update rejection steps | Body words |
|---|---:|---:|---:|---:|
| i16 repeated debit and adjustment | 52 → 19 | 14 → 2 | 22 → 27 | 315 → 60 |
| u128 repeated debit and adjustment | 31 → 16 | 7 → 1 | 22 → 26 | 133 → 39 |
| i128 two opposing groups | 34 → 20 | 6 → 2 | 22 → 24 | 254 → 96 |
| i128 alternating 31 updates | 146 → 41 | 31 → 1 | 22 → 51 | 1,278 → 93 |
| i128 alternating 32 updates | 150 → 45 | 32 → 2 | 22 → 52 | 1,318 → 133 |
| i128 alternating 33 updates | 155 → 50 | 33 → 3 | 22 → 52 | 1,360 → 175 |
| i128 alternating 65 updates | 299 → 89 | 65 → 5 | 22 → 52 | 2,672 → 302 |
| u128 alternating 65 updates | 234 → 84 | 65 → 5 | 22 → 52 | 1,061 → 191 |

The 32-operation planning window leaves separate checks around some
window boundaries. The 33rd update in a sequence of equal-sized
credits and byte debits is one example. An enclosing region can have
a cheaper valid plan than this bounded compile-time search finds.

Across 160 methods and 28,123 input pairs, observed return values,
panic payloads, logged prefixes and rejection order agreed with a host
oracle. Where two sites share the same handler the faulting source
index is an oracle classification, not an observable machine PC.
There were 3,716 cases where the final mathematical value was in range
after an earlier failure, and 80 of 514 logged cases failed after a
write. On the 11,191 successful inputs, decoded steps fell from
443,855 to 265,923 and RC accesses from 101,214 to 39,274. No successful
input took more steps.

Of 16,932 rejected inputs, **4,890 took more steps**. Up to 30 extra
steps appear in the first-failure examples above. The first check now
waits for the subtotal. Another 6,306 rejections used fewer steps.
Total rejection steps went from 838,725 to 576,336 and RC accesses from
142,926 to 27,540. No path increased RC usage. Total assembled words
across eight modules including shared panic helpers fell from 37,425 to
15,361. The sample intentionally stresses thresholds. These are raw
instruction and builtin counts, with no gas instrumentation, timing
or production traffic weighting.

## Assurance

- `receipts.py` checks both release revisions and requires the only
  compiler diff to be inside lowering. Every A B B A leg invokes each
  arm's own compiler and Sierra CLI. The old rlibs were unavailable.
  Both arms therefore use the candidate Sierra serializer, with exact
  CASM text matching against the corresponding pinned CLI, including
  hints. The retained words and helper offsets are produced by that
  serializer. Friendly declarations bind the numeric entries to callers.
- `dispatch.py` executes those words with an independent decoder and
  arithmetic oracle. It verifies contiguous range-check writes and
  returned cursors. It rejected 11,798 flipped comparisons specifically
  on RC constraints and reproduced 1,712 outcomes and RC traces using
  P−1 for nonzero witnesses.
- `edits.py` independently sums bounds over each prefix and each
  complementary suffix, checks the ordered Sierra operations and
  compares unchanged methods after normalizing relocated panic calls.
  All 80 expected controls were preserved. For each changed method it
  detects a wrong arithmetic literal by execution and an altered hint
  threshold by structural checks.
- `Segment.lean` and `segments.py` instantiate the general
  `Crest.fuse` theorem for all **132 retained checks** of the 80
  transformed methods. Each certificate covers arbitrary byte
  arguments, a free opening balance and the original checked failure
  tag. It bounds every intermediate subtotal and relates the next
  checked result to the same affine coefficients used in the word
  replay. Eligibility of a given handler equivalence still depends
  on binding the original program to that source partition.
- Lean reduced 172 signed and 106 unsigned symbolic branch paths over
  all 80 changed candidate methods, including both signed fault
  directions even when the typed input precludes one. Each batch removes
  only unreachable leading words. Every relative branch, call and
  payload is unchanged. The expected observables include the exact
  affine values of the compared operands, RC writes, returned cursor,
  success result and panic frame. `Unsigned.lean` adds support for
  assignments one cell ahead of AP and proves the unsigned RC predicate
  uniquely selects success or failure even with a nonbinary field hint.
  The signed predicate comes from `../relationcheck/Paths.lean`.

The scripts translating source schemas, supplying hint metadata and
partitions, and binding method names are trusted. Lean evaluates a
restricted model of the observed instruction classes. Its correspondence
to the VM, completeness of general compiler analysis and the
lowering implementation itself remain separate obligations. The original
methods and unchanged controls are covered by concrete checks. See
`../crest/Crest.lean` for the general source-level certificate.

## Replay

Run from the challenge root. Capture host was an Apple M4 Max on macOS
15.3.1 with Python 3.14 and Lean 4.36.

```sh
python3 rounds/crestcheck/dispatch.py
python3 rounds/crestcheck/edits.py
python3 rounds/crestcheck/segments.py
python3 rounds/crestcheck/signed_paths.py
python3 rounds/crestcheck/unsigned_paths.py
# With the two pinned release trees, including candidate assembler deps
python3 rounds/crestcheck/dispatch.py --rebuild
```
