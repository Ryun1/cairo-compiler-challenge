# Independent order checks through selected values

Before measurement. Compare 16cd0d6e568ca5f4fca6442813e1cf7173016d7b
(standalone transitive order) against the candidate in workspace/orderjoins.
The expected benefit is removal of guards that hold on every incoming
edge despite differing definitions at the join. A single weak, unknown
or reversed edge can invalidate a conclusion. The returned values, tie
case, order of failure, exact message, any earlier observable writes and
a live difference must remain intact.

Exercise signed and unsigned widths from 8 to 128, ties and extremes.
Include nested minima and maxima, clamping with sorted and unsorted
limits, multiple predecessor assignments, independent substitutions,
rotated equality tests, a weak edge among strict ones and an unsafe
alternate with a unique failure. Use a separate source oracle, interleaved
release ABBA captures, actual words, false hints and machine-checked
branch partitions where feasible. Preserve unchanged valid cases and
any observed regressions. Raw instruction, RC and size counts only.

## Observations

Version 72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3 shrinks 110 of the
190 methods. In the other 80, words and hints match after relocation of
calls to verified constant panic helpers. The changed methods include
two independently selected values, nested minima and maxima, a sorted
pair passed on to clamping, equality through three alternate
assignments, a comparison after a stored log value, and signed and
unsigned live arithmetic. The other methods include both essential
checks and missed optimizations.

| i128 method | Steps on a path with maximal observed saving | RC writes on that path | Method words |
|---|---:|---:|---:|
| Return the ordered pair | 17 → 13 | 2 → 1 | 48 → 27 |
| Three possible assignments | 21 → 17 | 3 → 2 | 65 → 44 |
| Nested minimum | 29 → 19 | 5 → 2 | 97 → 45 |
| Validate bounds then clip | 26 → 20 | 5 → 3 | 99 → 62 |
| Sort then clip | 31 → 24 | 5 → 3 | 104 → 63 |
| Independently selected min and max | 23 → 19 | 3 → 2 | 65 → 44 |
| Rotated equality proof | 14 → 9 | 0 → 0 | 58 → 41 |
| Preserve logged amount | 22 → 19 | 2 → 1 | 70 → 50 |
| Guarded live subtraction | 21 → 18 | 3 → 2 | 87 → 67 |

The last example still computes the distance, including overflow on
signed extrema. It reaches the same size as the corresponding live
subtraction without a redundant guard. Changing a single incoming
assignment to allow `(b,c)` with only `a>=b` and `a>=c` preserves
the final check. Neither weak order alone nor the presence of an
equality on two out of three choices is sufficient to remove a tie test.

Two valid equalities remain unresolved. With `x = min(a,b)`, a return
when `x < a` leaves the equality `x == a`. One direction follows from
the merge and the other from the local return test. `meeting` and
`meetingrev` cover this case and its mirrored maximum. Both remain at
62 words on i128. The emitted comparison trees still contain the
equality tests. Both methods are retained in the control population.

### Aggregate replay

All 114,190 input triples agreed on the return, panic payload and
observable local writes. This included 13,142 panics and 6,010 logs.
Each triple set contains every combination from a width-specific
boundary set plus 65 seeded random triples. These are synthetic
observations on an Apple M4 Max, macOS 15.3.1, without gas metering.
They carry neither application traffic weights nor a timing estimate.

| Population | Inputs | Shorter | Steps | RC writes |
|---|---:|---:|---:|---:|
| Changed | 66,110 | 61,525 | 1,517,032 → 1,152,828 | 200,021 → 109,565 |
| Controls | 48,080 | 0 | 1,005,440 → 1,005,440 | 98,972 → 98,972 |

There were 57,065 executions with fewer RC writes. No input took more
steps or more RC writes. Modules including shared helpers totaled
14,909 → 10,859 words. There were 710 observed pairs of paths.
Replacing a nonzero flag by the field element −1 preserved all 1,420
challenged outcomes. Every one of the 3,430 branch inversions failed
a range check. Separate mutations to the first comparison of each of
the 190 methods caused incorrect results on small inputs. The additional
100 wrong parameter copies and 10 corrupted tags also changed results.

## What was established

Both numeric Sierra, CASM and words were captured twice per compiler in
A B B A order. Named Sierra identifies the methods and numeric declarations
bind the argument order, return layout and entry address. The word
interpreter compares every observation against the direct Python oracle.
All ten signed and unsigned width combinations are included.

The formal path check has two independent parts.

1. `recover.py` proposes decision trees by forcing every branch
   combination, even impossible ones, and sampling zero and the three
   basis vectors. This exploratory generator bypasses RC checks to
   obtain the coefficients. These guesses are **never** accepted as a
   certificate on their own. `Orders.lean` independently describes the
   source observations. Lean proves all 17 recovered decision trees
   equal the corresponding sources over arbitrary integers. The 18th
   identity handles the absolute difference with representable inputs
   and a result overflow test, covering both live subtraction methods.
2. The kernel evaluates the previously independent signed, unsigned
   and comparison word models on unmodified candidate words. The model
   extensions load the single observed log cell and route the signed
   subtraction suffix through its signed evaluator. The proof checks
   the full symbolic operand on each edge, the RC sequence and cursor,
   success frame, log and exact failure message. Comparing equal integer
   values does not implicitly establish equal variable names. Every
   branch of the proposed tree must reach its specified result through
   the actual word sequence. Syntactically possible but infeasible
   outcomes are also checked, including negative distance and signed
   underflow. There are 920 branch paths over all 190 candidate methods.
   Identical word sequences with identical goals were reduced once,
   leaving 641 Lean kernel reductions.

The trusted boundary includes hand-modeled sources, the branch-to-goal
generator, hint and layout binding, and the correspondence of the
restricted interpreter to Cairo VM behavior. The baseline received
concrete differential replay. The kernel checks concern the emitted
candidate paths. This is evidence about these inputs and translations,
separate from verifying an arbitrary invocation of the optimizer.

## Repeat

Run from the challenge root with Python 3.14 and Lean 4.36. The first
four commands consume the archived images. Capture needs both pinned
release trees with assembler dependencies and compares against the archive.

```sh
python3 rounds/joinordercheck/observations.py
python3 rounds/joinordercheck/changes.py
python3 rounds/joinordercheck/source_proofs.py
python3 rounds/joinordercheck/prove_words.py
python3 rounds/joinordercheck/pins.py
```
