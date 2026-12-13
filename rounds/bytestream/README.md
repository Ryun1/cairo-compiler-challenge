# Eliminate a repeated match feeding a loop tail

Pre-run hypothesis, baseline `c06331688d5c1b677c9b4969c330dbb34461ab03`.
Some option-producing adapters match one result and then pass it through
a join into a second match. On the edge where the same arm is already
known, skip packing and reloading the whole loop state by directly
entering a small duplicate of the tail continuation. Keep the fallback
edge intact. This should reduce per-element costs for idiomatic chained
options and byte iteration. It can add static words and change gas.

Require the same variant and types, sole incoming arm, fresh SSA names,
no shared partial effects, no omitted checks or withdrawals, bounded
code growth and no reliance on specific names or source sizes. Use
release A B B A and A A A A controls, ordinary source with successful
and malformed cases, unchanged core and Starknet suites, static size
and emitted code checks, and Lean for the transformation. Separate
compiler results from any corelib change.

## Compiler-only result

The candidate `560b627248f22fff3c6da423e5c24b57b97bbc4f` generalizes this
to generated loops where a tag reaches a small closed continuation. The
lowering guard checks the original variant, types, ownership and remapping,
incoming edges, payload use, size limits, fresh constructor outputs and a
direct recursive transfer. The unknown fallback still matches the tag.
Specialized first iterations obey the same guard. The optional inliner
avoids cloning a large specialized body with multiple recursive transfers
back into the original loop.

Measured on Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1.
Both sides ran the same instrumented tests with their release binaries.
Steps, holes and range-check cells come from the VM, gas from the test
runner. No wall-clock proving, fee or available-gas equivalence claim.

| Source and inputs | Steps | Gas | Holes | Range checks |
|---|---:|---:|---:|---:|
| Two queues of 96 items | 8,044 → 6,984 | 859,090 → 744,450 | 865 → 1 | 385 → 385 |
| First queue only, 96 items | 3,628 → 2,952 | 394,450 → 318,210 | 865 → 1 | 193 → 193 |
| Byte checksum, 96 bytes | 10,093 → 9,034 | 1,165,860 → 1,059,960 | 478 → 478 | 1,339 → 1,339 |

Two independent A B B A records agree for all 116 tests. The A A A A
control has no differences. The candidate reduced steps and gas for 79,
holes for 60, and increased none of the recorded counters. This includes
empty inputs, checked overflow of both accumulator and changed payload,
and negative controls that transform the payload before the second match.
The latter kept identical counters. The 59 language and 87 Starknet tests
reduced steps and gas in four checksum cases and changed nothing else.
Among 738 active core tests, four byte-span tests improved and all other
counters tied. The same three printing tests were ignored as in spectrum.

The standalone queue and checksum grow from 192 to 221 and 713 to 740
CASM words respectively. Pilot single runs of checksum alone in
`pilots.json` retained the size cost of splitting only the recursive
entry (894), also splitting the specialized version (887), then protecting
the inlining budget (740). Pilots are diagnostic only.

## Assurance boundary

`Tail.lean` proves the tag case distinction with arbitrary fallback and
continuation and proves that the emitted arithmetic branch constraints
admit exactly the right overflow direction for a u64 plus u16. The Rust
matcher, typing, alias and profitability checks are outside that theorem.
`bytecode.py` symbolically follows one admitted queue iteration in the
recorded CASM, starting at offset 71. It covers both queue conditions,
both hint results, the range-check equations, reads, writes, panic payload,
stack movement, return or recursive transfer. It excludes the accounting
for gas and the admission check itself from result comparison. It reached
79 and 96 distinct PCs. Of 284 one-slot operand edits at 78 sites,
281 were detected and three referenced the same symbolic value at both
offsets. This Python interpreter and artifact extraction are trusted,
and the inspection covers the fixture only. There is no proof of the
compiler, VM or surrounding recursion.

## Reproduction

From the challenge root with Lean 4.36.0, run the first command for
offline verification. For a live replay place clean trees of the pinned
revisions under `workspace/spectrum` and `workspace/elisionrun/bytestream`
with their release cairo-compile, sierra-compile and cairo-test tools.
Pinned binary digests in the records are machine-specific. The Rust
checks were `cargo test --release --locked -p cairo-lang-compiler -p cairo-lang-lowering --lib`
(27 and 102), `scripts/rust_fmt.sh`, and
`scripts/clippy.sh -p cairo-lang-compiler -p cairo-lang-lowering`.

```sh
python3 rounds/bytestream/review.py
python3 rounds/bytestream/review.py --rebuild
out=$(mktemp -d)
candidate=elisionrun/bytestream
python3 rounds/bytestream/cases.py "$out/control.json" --baseline spectrum --candidate spectrum
for trial in one two; do
  python3 rounds/bytestream/cases.py "$out/$trial.json" --baseline spectrum --candidate "$candidate"
done
python3 rounds/language/examples.py "$out/language.json" --application --baseline spectrum --candidate "$candidate"
python3 rounds/flow/core.py "$out/core.json" --baseline spectrum --candidate "$candidate"
```
