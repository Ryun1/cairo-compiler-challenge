# Reuse a nonempty check on immutable snapshots

Hypothesis before implementation. In real loops and standalone code,
the source often checks a view is nonempty immediately before popping
or reading its first or last element. If generated code still tests the
same snapshot twice, make the useful pop perform the test and keep
the original empty continuation. A profitable shape must preserve
the exact view, order of side effects, earlier panic and gas-observing
operations and the direction. Widths must have an invertible field
representation and the relevant Sierra operation must be available.
Reject any candidate that relies on a 32-bit length invariant.
Measure controls with empty and aliased views, short and repeated input,
both directions, mixed use and effects. Compare the pinned preceding
read-tail candidate and the new candidate on assertive metered source
and normal dispatch. Validate the lowered code independently, and
check the generic rule and emitted branch guards in Lean.

## Selected transformation

A is `a618defeea0633368b040768d6aa78e107de6df8` (readtail).
B is `0032aa180593485bf2eb0c9581099c12a834864f` (checkpop).
A's emptiness test already uses a front pop with dead successful
outputs. A subsequent read or pop may still test the identical
snapshot. B keeps the first empty continuation and uses the last
operation and successful arm. Both directions test the exact same
end-minus-start. There is no conversion to element count, no
integer arithmetic and no new operation. The width hypothesis for
division therefore drops out.

In a longer run of guards, single-predecessor blocks allow the
compiler to traverse each chain once. The pass rejects intervening
statements, different source IDs, live output values and operations
missing from the backend capability set. Existing statement reordering
can sink the source-level log append into the successful branch
before this phase. The resulting code retains the append there.
The tests check the log on both outcomes.

## Results

The release pilot, AAAA and two subsequent ABBA pairs agree over 68
focused cases. Steps fall in 58, estimated gas in 62 and holes in 51.
No tracked resource rises. The range-check count stays unchanged in
every case. The ABI and four selectors agree, the Sierra length
changes from 727 to 683 and the CASM size from 1,342 to 1,237 words.

| Metered activity stream | Steps | Estimated gas | Holes |
|---|---:|---:|---:|
| Scan 1,024 events | 41,051 → 39,003 | 4,535,300 → 4,330,500 | 2 → 2 |
| Reverse search, match near start | 35,663 → 33,639 | 3,779,780 → 3,577,380 | 2 → 2 |
| Reverse search, no match | 35,915 → 33,869 | 3,806,660 → 3,602,060 | 2 → 2 |
| Forward search, return tail | 33,257 → 31,465 | 3,487,250 → 3,308,050 | 3 → 3 |
| Forward search, no match | 31,833 → 29,785 | 3,326,880 → 3,122,070 | 5 → 4 |
| Dispatcher, scan | 78,024 → 75,976 | 8,580,570 → 8,375,770 | 3 → 3 |
| Dispatcher, reverse search, no match | 72,863 → 70,817 | 7,849,150 → 7,644,550 | 3 → 3 |
| Dispatcher, empty input | 170 → 169 | 79,230 → 78,130 | 12 → 3 |

The scan begins with the same counters as the selected unit-clip
revision. Its savings here are incremental. Each nonempty iteration
saves two instructions. The early reverse match uses 14,430 steps
instead of 14,432. These are synthetic applications with setup and
result assertions. The generated dispatcher includes Serde and
local library calls. Measurements come from an Apple M4 Max,
14 logical cores, macOS 15.3.1, Rust 1.97.1, Python 3.14.6 and
Lean 4.36.0 with concurrent work. There is no wall-clock, network
or prover performance claim.

## Assurance

The generic rule in `Guard.lean` relates arbitrary typed lists, chains
of mixed front and back guards, hidden windows, actual element addresses
and independent failure and success continuations. `Pop.lean` checks
the original and rewritten return stacks through 28 concrete paths,
including forward and reverse readers, one- and two-cell elements, an
alternate direct first-element use and a reference parameter carrying
a mutable cursor. Every conditional must test exactly the same extent.
This proves the second panic unreachable in the modeled wrappers.

The Lean kernel checks 22 generic and dependency obligations and the
28 concrete cases. Every retained CASM instruction and hint record
is independently reassembled. All 671 word mutations and three hint
mutations are rejected. The two unrelated-source and advanced-cursor
controls retain identical machine words. The checks account for
relocation of the bounds panic helper after the other panic helper
disappears. Disabling front pops reproduces the baseline probes.

The compiler's Rust implementation, the complete VM, explicit gas
observations and out-of-gas thresholds lie outside the equivalence
claim. Forty typed cases check hidden backing values at both ends
of spans with one to four cells per element. The 12 additional
guards include different snapshots and panic codes, live outputs,
mutated state, variable indexing and nested non-copyable elements.

## Reproduction

All 122 lowering tests, workspace formatting and lowering clippy
passed. Separate ABBA comparisons left 59 language, 87 Starknet
and 738 active corelib cases unchanged. Three existing print tests
remain ignored. These are controls for unrelated behavior.

`python3 rounds/checkpop/check.py` checks receipts and proofs.
Add `--rebuild --focus` to relink the pinned release trees and rerun
the focused samples. Use fresh paths when regenerating receipts.

```sh
# In each pinned checkout
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/checkpop/benchmark.py A rounds/checkpop/emitted-A.json
python3 rounds/checkpop/benchmark.py B rounds/checkpop/emitted-B.json
python3 rounds/checkpop/benchmark.py results rounds/checkpop/results.json
python3 rounds/language/examples.py rounds/checkpop/language.json --application \
  --baseline elisionrun/readtail --candidate elisionrun/checkpop
python3 rounds/flow/core.py rounds/checkpop/core.json \
  --baseline elisionrun/readtail --candidate elisionrun/checkpop
python3 rounds/checkpop/check.py --rebuild --focus
```
