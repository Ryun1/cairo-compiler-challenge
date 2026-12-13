# Carry state across a reconstructed enum

The post-optimisation SHA-256 Sierra still contains three snapshot pop
operations that build an Option, join with a live updated span, then
immediately inspect the Option and join again. Explore a general
transformation for a one-to-one set of incoming variant constructions
and arms carrying additional state through a shared continuation.
Expect fewer branches and stores on real accounts and on ordinary
stateful code using Option or Result. Do not duplicate operations or
change their order. Require exact type, variant, use, edge, dominance
and live state checks. Protect panics, non-copy values, implicit
arguments and other exits. Measure cold size, steps, holes, builtins
and gas against the previous default compiler in repeated interleaved
runs. Record any negative controls and regressions.

## Results and decision

Compiler `d83ac0f5cefea612bf988caff826020e99ce5b14` on perf/enum-continuations,
based on `ff49ec253133672e7c065f35a46c499437e6ae3f`. Local research candidate.
The pass handles 2 to 16 variants, only distinct closed arms that do no
early reads of the state, with exact matching payload types. A trailing
repacking of a ref parameter after an enum construction is permitted.
No code is cloned. All 89 release lowering tests, formatting and scoped
Clippy passed. The patch in results/enumjoin.mbox replayed to the same
tree on the baseline. The two lowering snapshots cover both a transformed
span and a rejected early read.

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1. Single Rayon
thread, A B B A. Both focused series and both signature series were
identical and their same-build controls were stable. Local estimates
include the test wrapper. They do not measure network fees or proof time.

| Example | Steps A → B | Estimated gas A → B |
| --- | ---: | ---: |
| Three reads, empty input | 55 → 46 | 5,700 → 4,500 |
| Three reads, two elements | 61 → 50 | 6,100 → 4,900 |
| Three reads, three elements | 64 → 52 | 6,300 → 5,100 |
| Pop and append, owned array | 204 → 197 | 20,820 → 20,020 |
| Jezero SHA-256 validation | 1,520,685 → 1,495,582 | 4,109,020,579 → 4,106,510,279 |
| Jezero BLAKE2s validation | 380,519 → 379,649 | 51,428,190 → 51,341,190 |

Seven of 14 constructed cases improved. The Result, three-way enum, loop,
ref helper, early read and required-field tests had unchanged counters.
One of 87 Starknet tests improved. Five non-account classes were identical.
The two signature classes lost 34 and 28 words respectively with unchanged
ABI and selectors. The seven-class comparison retained compatibility status.

Of 738 active corelib tests, 10 improved and one had a tradeoff. Core
SHA-256 byte-array processing rose from 143,380 to 144,049 steps, 21,970 to
22,017 range checks and 52,934,640 to 52,995,710 estimated gas. Holes fell
from 60,581 to 58,733. This counterexample prevents a universal cost
claim. Do not promote the pass unconditionally on these measurements.

[Lean](Thread.lean) shows typed payload and state forwarding for arbitrary
effectful arm and continuation functions, including failure. It assumes
the correct arms and SSA inputs were selected and that state is not read
before the second join. It does not verify the Rust recognizer, stack,
gas or arbitrary lowered graphs.

## Reproduction

Use the release setup in [the previous round](../lengths/README.md),
baseline matshare and candidate enumjoin. Review retained receipts and
use a new output directory for all new samples.

```sh
python3 rounds/diamonds/review.py
out=$(mktemp -d "$PWD/results/diamonds.XXXXXX")
for tree in matshare enumjoin; do
    for tool in signature classes; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$tool $tool.rs
    done
done
for pair in control:matshare one:enumjoin two:enumjoin; do
    python3 rounds/flow/signature.py "$out/${pair%:*}.json" --baseline matshare --candidate "${pair#*:}"
done
for pair in aa:matshare fixtures:enumjoin again:enumjoin; do
    python3 rounds/diamonds/fixtures.py "$out/${pair%:*}.json" --baseline matshare --candidate "${pair#*:}" --application
done
python3 rounds/global/compile.py "$out/classes.json" --baseline matshare --candidate enumjoin
python3 rounds/flow/core.py "$out/core.json" --baseline matshare --candidate enumjoin
```
