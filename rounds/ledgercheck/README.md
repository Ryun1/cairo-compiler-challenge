# Independent multi-pass transaction checks in one compile

Before testing. The integrated compiler at af2058f56 combines several
previously isolated arithmetic transformations. Generate typed mixed
transaction programs, compile the roots in shared source modules and
evaluate the actual emitted words and hints with an independent
interpreter. Use a separate host source model with checked-order signed
integers. Verify every exposed intermediate, the first panic, and
branches and logs on both sides of failure. Bind the named wrappers to
their actual entries and retain unfavorable results. This is a
correctness sweep against source semantics on one compiler, distinct
from isolated A B B A performance or proof-cost comparisons.

The initial two-function smoke test compiled a wide helper with
`#[inline(never)]`. Keep that explicit control and also exercise the
same caller bodies with default helpers and forced inlining. These are
three legally distinct source policies, each required to agree with
the host model. Report execution and size differences as effects of
those policies only. No comparison with a prior compiler is implied.

For the default isolated policy also replay the *called* quadratic
helper symbolically in Lean. It should return the two spreads and
the unmodified first product for all half-width factors, with a zero
panic tag and no hints. Bind the actual call arguments, entry and
result types. Perturb one input to a product as a negative control.
This additional scope concerns the specialized helper body only.

## Results

Pinned integrated compiler af2058f56c179ff71c60c061ea736c0134499f9f.
Each policy was captured twice in A B C C B A order on an Apple M4 Max,
macOS 15.3.1, Rust 1.97.1 and Python 3.14.6. A second independent
capture reproduced all artifacts. The interpreter counts instructions
through return and constrained RangeCheck cells. It excludes caller
setup, network gas, proving and wall time.

Each width from i16 through i128 has one generated module containing
26 public transactions. Friendly-name Sierra order, numerical Sierra
entry declarations, exact parameter types and CASM offsets identify
the roots. Each return includes a unique seal to catch mixups. Scenarios
include balance changes, spread calculations, price differences,
opposite signs, an observed prefix, live intermediate values, explicit
panic points, wrapping status and a write followed by a fallible update.

| Policy on the private helper | Instructions | RC cells | i128 module words |
|---|---:|---:|---:|
| Never inline | 3,777,032 | 677,795 | 4,334 |
| Default | 2,250,196 | 298,355 | 4,342 |
| Always inline | 2,120,810 | 298,355 | 4,276 |

The totals cover the same 79,560 executions per policy. All three
policies matched the independent source oracle for 60,808 successful
returns and 18,752 panics. Of 5,304 logged outcomes, 724 wrote a value
before failing. Another 1,248 runs used a nonbinary nonzero witness.
Across the 12,240 spread-dependent rows, default took fewer steps than
never and more than always. Other rows had identical instruction counts.

### Single-caller reproduction

The default versions are in `mark.cairo` and `net.cairo`. Only the
annotation above `rates::spread` changes in the alternatives.
Both take the same success input `(100,3,7,-9,5,2,3,5,7,true)`.
The last column sums instructions over all 765 inputs for that caller.

| i128 entry | Helper policy | Module words | Call sites reached | Steps | RC cells | All steps |
|---|---|---:|---:|---:|---:|---:|
| mark_in | Never | 607 | 8 | 428 | 90 | 330,140 |
| mark_in | Default | 618 | 1 | 36 | 2 | 28,756 |
| mark_in | Always | 593 | 0 | 26 | 2 | 20,998 |
| net_in | Never | 707 | 8 | 436 | 92 | 335,974 |
| net_in | Default | 718 | 1 | 44 | 4 | 34,590 |
| net_in | Always | 692 | 0 | 33 | 4 | 26,175 |

In these two examples default specialization avoids wide arithmetic but
retains the call and increases module size relative to never. An inline
decision based on the specialized helper could recover another 10 or 11
instructions in the example. The i128 specialization also emits six
multiplications where four distinct products suffice. Other callers
or many uses of the same helper can have different code-size tradeoffs.

The Lean 4.36.0 gate symbolically executes eight default helper bodies
from their actual entries. The half-width arguments imply that every
product, difference and final sum fits, including MIN times MIN.
The helper always returns the success tag, both differences and the
original first product. Changing the first multiplication to use a
different factor fails the symbolic specification and alters the
concrete success result in all eight cases. The Python mapping of
source to machine inputs, decoder and helper extraction remain trusted.
The surrounding transactions have finite execution coverage.

## Reproduce

Run these from the challenge root with Python 3.14 and Lean 4.36.0.

```sh
python3 rounds/ledgercheck/replay_deals.py
python3 rounds/ledgercheck/helpers.py
python3 rounds/ledgercheck/prove_spread.py
```

The first two accept `--rebuild` to repeat collection against the
release build in `workspace/certified`. The compressed JSON receipts
include all generated sources, Sierra, hint maps, words and build pins.
The two independent assembly paths must agree, with gas checking
enabled. The columns describe these inputs and policies on one
compiler. They do not measure a release-to-release speedup.
