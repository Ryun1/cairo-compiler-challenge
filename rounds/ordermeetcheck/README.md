# Check mixed order ties at emitted method boundaries

Before measurement. Use 72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3
against the candidate in workspace/ordermeet. A selected minimum
or maximum with a later weak fact in the other direction may admit
an equality. Expect removal of the previously missed equality branch
in both orientations. A lost order on one incoming edge, a later
comparison against a different input or a single weak tie must still
distinguish its observable outcomes.

Test all five signed and unsigned widths including extremes, ties,
both guard directions, live selected values and priority of distinct
early and late failures. Capture interleaved release images, run both
on a single baseline VM, separately check all outputs and panic cells
against host arithmetic and independently check emitted paths where
supported. Retain misses and regressions. Resource counts are specific
to the measured functions and inputs.

## Results

Candidate `172685f8e95b18e93fcb2f56ea1741b6d0eaebe6`. Measured on
an Apple M4 Max, macOS 15.3.1, Rust 1.97.1, Python 3.14.6. The two
compilers produced repeatable release images in A B B A order. One
baseline runner executed both sets of Sierra inputs in A B B A order.

The two missed equality guards in [joinordercheck](../joinordercheck)
are gone across all widths. The same holds for nested minima and
maxima, a later converse through an intermediate operand, and selecting
a live pair. In total 100 of 160 methods shrank. The other 60 matched
after normalizing call displacements to checked panic helpers. These
include a join that loses the required order on exactly one edge,
a weak tie that must remain reachable and an unrelated comparison.
Total assembled module words, including shared panic handlers, fell
from 12,550 to 10,530.

| i128 inputs all equal to the minimum | Steps A → B | Holes A → B | RC, both | Method words A → B |
| --- | ---: | ---: | ---: | ---: |
| Original minimum or maximum miss | 19 → 16 | 11 → 4 | 2 | 62 → 46 |
| Nested minimum or maximum | 26 → 23 | 11 → 4 | 3 | 81 → 65 |
| Earlier faults permitted, plateau reached | 33 → 30 | 2 → 2 | 3 | 99 → 81 |
| Return a pair or reject equal inputs | 31 → 28 | 3 → 3 | 2 | 78 → 62 |

The common VM matched the reference on all 4,320 calls, 1,250 of which
returned expected panics. There were 2,170 shorter cases, no slower
cases and no extra range checks or holes. This targeted distribution
treats every triple drawn from three values equally, including every
weak order and both endpoints. These simple methods have no gas
builtin. The new optimization often removes an equality branch with
no associated range check, so it does not save RC writes here.

The independent word interpreter made 96,160 paired comparisons,
including 26,672 panics, with more values near the bounds and seeded
random triples. All matched host arithmetic. Of these cases 44,727
saved instructions and none took more. The two sets overlap. On
representatives of 720 observed pairs of execution paths, all 3,560
false comparison choices failed range checks. Nonbinary true choices
were also accepted in 1,440 replays. Mutations reversed the first
comparison in each of 160 candidate methods and altered 170 reachable
panic payloads. All yielded observable differences. The payload tests
required an actual panic with the altered payload at the original input.

The unchanged [userreplay](../userreplay) suite also passed on this
pair. For all five ordinary modules the separately built numeric
Sierra, named Sierra and CASM text had one identical combined SHA-256
digest `3d056a808962945f4c87fe1c1e0ec811fc69aba3f9e8d59c9d59dfac9611c130`.
All 422 calls retained their exact results, gas where metered, steps,
holes and builtin counts. The SHA-256 digest of the transcript on both
arms matches the previous candidate's archive,
`60b8fd1fff66402c0aeeebdf2787c127bea7c4baffe881a10f6130b65722cd0d`.

## Proof boundary

For each of 160 methods in each image, reconstruct a candidate decision
tree by exploratory execution over basis vectors. The exploration may
follow infeasible paths and deliberately bypasses range checks. It
makes a proposal only. Two independent kernel checks must follow.

1. The source functions in `Meet.lean` and the two prior misses in
   `joinordercheck/Orders.lean` describe the results, including exact
   fault labels. Lean proves each of 26 distinct recovered
   decision trees computes its source result for arbitrary integers. `Evidence.lean` gives
   relational semantics to the whole tree, allowing each hinted branch
   to use any flag admitted by the emitted range check and taking
   equality decisions from the encoded field difference. For three
   inputs from a common interval of width in 1 through 2^128, a permitted
   result exists if and only if it is the source result. This applies
   to any lower bound, including the negative signed minimum.
2. The order word model checks both arms' original word sequences,
   symbolic operands at each test, hint sites, range-check cursor and
   values, return cells, panic calls and payloads. The generator binds
   the actual hint thresholds and inputs separately at each width.
   There are 1,250 baseline and 1,010 candidate paths, including
   infeasible ones. Identical word suffixes with identical symbolic
   obligations need one proof each, for 226 kernel reductions. Signed
   and unsigned operands share the same difference bounds.

These proofs rely on the source transcription, Python path and layout
bindings, the restricted word interpreter's correspondence with Cairo
VM semantics and the ordinary Lean trust boundary. They cover these
compiled images only. They do not certify the compiler in general or
measure proof costs.

## Repeat

From the challenge root, using Python 3.14 and Lean 4.36, these commands
use the retained images. The first verifies the stored VM observations
offline. The next two replay the independent word interpreter.

```sh
python3 rounds/ordermeetcheck/measure_meet.py check
python3 rounds/ordermeetcheck/measure_meet.py independent
python3 rounds/ordermeetcheck/adverse_meet.py
python3 rounds/ordermeetcheck/prove_meet.py sources
python3 rounds/ordermeetcheck/prove_meet.py paths
```

For a fresh replay, use the two pinned clean release compiler trees
in `workspace/orderjoins` and `workspace/ordermeet`. Before reclaiming
release Rust libraries, run the first two commands, which create
the baseline runner and recapture the code against the archive.
Skip preparation when a matching cached runner exists. Live calls
execute the stored Sierra twice per arm and compare with the archive.
The older application controls need the release CLIs as well.

```sh
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/orderjoins --runner-dir workspace/ordermeetcheckrun/vm
python3 rounds/ordermeetcheck/measure_meet.py capture
python3 rounds/ordermeetcheck/measure_meet.py live --runner-dir workspace/ordermeetcheckrun/vm
python3 rounds/ordermeetcheck/controls_meet.py --runner-dir workspace/ordermeetcheckrun/vm
```
