# Prove the index and range cursor advance together

Before measurement. Follow the independent IntRange bound with a
separate zero-origin proof for the indexed read itself. In a private
for loop over a standard range from zero, with the same iterator
suffix forwarded on the only back edge, the yielded u32 index equals
the number of prior back edges. If a copyable input span has no other
uses than the read and unchanged recursive argument, feed the
remaining snapshot after each successful access instead. Its length
need not equal the range end. A shorter span must fail at exactly the
original read. Keep the original iterator, the read's miss handler,
external effects and the observed index.

Reject nonzero starts, offset expressions, reinitialized cursors,
accesses followed by continue paths that bypass the read, additional
observers and custom iterators. Require matching corelib definitions,
typed equality, a unique parent entry and a single predecessor for
the binding. Verify both the mathematical cursor relation and actual
read ordering with unequal inputs. Check runtime counters on standard
for loops and existing controls with repeated ABBA. Preserve tiny
and adverse cases.

## Results

Release fca6bb064 → 7c6cc792a. Apple M4 Max, macOS 15.3.1, Rust
1.97.1, one Rayon thread. Same-code control, two identical ABBA
trials. Of 204 cases, 119 use fewer steps and gas and 116 fewer
checks. Paired reads for 256 rows use 11,593 → 9,537 steps and
772 → 258 checks. One short terminal case increases estimated gas
by 10. There are 26 hole increases of at most six. Of the 249
earlier range tests 123 improve all three counters, ten have more
holes, with a maximum increase of 510 for choose at 256 rows.
The other 1,148 tests plus 738 core tests retain identical counters.

The batchcheck cursor replay supplies actual runtime records. For
4,096 rows and two totals the earlier range proof plus cursor
change gives 184,334 → 110,633 → 90,153 steps and 32,764 → 8,198
→ 4,102 checks. The cursor alone reduces steps, checks and gas
on 3,510 of 3,750 matched calls with no measured regressions there.

Run `python3 rounds/rangecursor/review.py`. Follow rangefor's
instructions with rangefor as baseline and rangecursor as candidate,
also repeating the rangefor fixtures. Applying cursor.patch at
fca6bb064 produced tree c9d58b2760e033d11822dca688d532b21d8d42fc.
The compiler tests for i16 and i32 adjustments now use snapshot pop.
The i32 case keeps both checked updates. Lint, format, 38 compiler
and 125 lowering tests passed. The Lean model assumes exact cursor
forwarding and single-use conditions. It proves equality of finite
prefixes including effects and early termination, given those facts.
