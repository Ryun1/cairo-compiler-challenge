# Static array lengths at function boundaries

Before measuring, inspect existing Sierra from the release compiler
c0aa387ee, including array construction, length, snapshot and loop uses.
Hypothesis: a call receiving an array with a statically known length but
runtime elements can retain that fact across a specialization boundary
without splitting its representation into individual arguments.
Target runtime checks, branches and padding in ordinary array consumers
including cryptographic frames. Preserve all append order, data, ownership,
panics, effects and gas withdrawals. Check empty and unknown lengths, mixed
callers and recursion carefully. Do not depend on any hash function's name
or semantics. Monitor specialization count and program sizes.

## Observed generated code and revised hypothesis

The release test program already specializes the padding helper for a
known 16-word input, the padding word and 13 iterations. Its body
creates 14 identical stack cells for zero, each passed to an append.
Before adding more specializations, address that repeated materialization
directly in the Sierra generator. Reuse one stack cell when all copies
of a deferred constant provably require a stored value in a straight-line
region. Avoid control-flow boundaries, calls, AP revocation, local
variables and consumers accepting immediates. Expect at most 13 fewer
steps per padded frame, fewer gas units and less code in the unchanged
SHA-256 account. No benefit expected for BLAKE2s chains. Measure repeated
and distinct arrays, branch and call controls, the two accounts, class
artifacts, corelib and Starknet tests. Use the default backend of be2120f8b,
whose canonical output should match c0aa387ee.

## Measured results

Compiler ff49ec253133672e7c065f35a46c499437e6ae3f on
perf/shared-materialization. The patch results/matshare.mbox applied to
be2120f8b reproduced tree 27240cbe97758cc7bcf6e1c5571cfd17a0c40882.
The pass follows duplicate outputs up to 64 statements ahead, requiring
that every leaf demands a stack value. Unknown AP changes, labels, local
slots, immediate-capable consumers and calls cut the search short. This
keeps the cost bounded even for long chains. For 64 equal constants the
pass only collected the last 32 savings.

All runner comparisons used release binaries in A B B A order with one
Rayon thread on an Apple M4 Max, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0.
The [same-build control](control.json) agreed with the previous default
compiler, and both runs [one](one.json) and [two](two.json) agreed byte
for byte. The account benchmark covers setup, constructor, one validation
and the result assertion on unchanged Jezero sources.

| SHA-256 validation | A | B | B | A |
| --- | ---: | ---: | ---: | ---: |
| VM steps | 1,550,091 | 1,520,685 | 1,520,685 | 1,550,091 |
| Estimated gas | 4,111,961,179 | 4,109,020,579 | 4,109,020,579 | 4,111,961,179 |

The difference of 29,406 steps (1.90%) equals 13 stores per frame across
2,262 frames. Estimated gas fell 0.072%. The BLAKE2s validation workload
was unchanged. Ten SHA-256 and two BLAKE2s test cases improved. Across
all 37, only steps and gas changed. This comparison uses the default
backend throughout and excludes division sharing.

The [class comparison](classes.json) showed 35,884 → 35,858 CASM words
on SHA-256. Its compiled hash changed. The external interfaces and six
other class records were unchanged. [23 active corelib tests](core.json)
and [three Starknet tests](fixtures.json) improved out of 738 and 87,
respectively. Three corelib print tests remained ignored. Distinct-value
controls retained the same counts. The upstream ERC20 transfer fixture
saved one step. The standalone ERC20 class stayed identical, so this
fixture result does not establish cheaper transfers. No counter increased.
No network fees, timing or proof throughput were measured.

## Assurance and reproduction

[Materialize.lean](Materialize.lean) proves ordered value observations
and early failure equivalence given equal cell contents, and proves the
minimum leaf count for closed duplication trees. For the actual changed
SHA-256 array segment the checker decodes all 45 original and 19 new
words and verifies 15 identical ordered writes to offsets 16 through 30.
It checks 19 one-bit changes to the new words. [The receipt](receipt.json)
reproduced on a fresh rebuild. The model assumes fresh stack cells, a
disjoint writable array, valid linear references, accurate extraction
and no observation of stack addresses or costs. It does not prove general
instruction selection, the compiler's analysis or the entire account.

One source-location fixture needed refreshing. Inspection showed a
single store before duplication and two removed stores in the panic
buffer. The final cargo release tests passed 76 generator and 27 backend
cases. Formatting and generator Clippy passed. Follow the [radix
setup](../radix/README.md), with workspace/divfusion and workspace/matshare
at the two commits above.

```sh
python3 rounds/lengths/review.py
python3 rounds/lengths/check_arrays.py --rebuild
out=$(mktemp -d "$PWD/results/materialize.XXXXXX")
for tree in divfusion matshare; do
    for tool in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$tool $tool.rs
    done
done
for pair in control:divfusion one:matshare two:matshare; do
    python3 rounds/flow/signature.py "$out/${pair%:*}.json" --baseline divfusion --candidate "${pair#*:}"
done
python3 rounds/global/compile.py "$out/classes.json" --baseline divfusion --candidate matshare
python3 rounds/lengths/fixtures.py "$out/fixtures.json" --baseline divfusion --candidate matshare --application
python3 rounds/flow/core.py "$out/core.json" --baseline divfusion --candidate matshare
```
