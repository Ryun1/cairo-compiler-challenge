# Compare byte spans at the same alignment

Before pilot. Baseline `5548d5c042df06c10d34b6b8baf169a8be3a14da`.
The common early exit on a matching tail can use the same representation
reasoning even when partial tails differ or the first offset is nonzero.
Compare the visible suffixes of both partial words by their exact marked
chunks, and the middle as full words. Keep checked length and a fallback
when alignment differs. Avoid growing class size by sharing cold paths
when profitable. This is a corelib-only follow-up using the same release
binaries as the baseline.

Require exact equality on every offset, mixed shifts, empty, short,
independent buffers, invisible prefixes, early mismatch and the public
iterator, serialization and ABI checks from the parent round. Track
long last-byte mismatch, equal data, first-byte costs and static sizes
separately. Compare A B B A twice with A A A A controls, broad core,
Starknet and language suites, and a Lean model of suffix normalization.
Retain pilots even if rejected.

The first direct normalization improved partial tails and shifted full
words, but dynamic unshifted equal views now leave 113 holes instead of
one. Before qualification test separating the unshifted raw equality
edge. Track ABI packet size and generic class size separately. Include
the actual generated wrappers for shifted ranges, all offsets and
partial lengths plus deliberately malformed hidden prefix inputs.

Check the combined change from c06331688 on the same Window workload in
a separate ABBA run. This is a library-only cumulative comparison. Do
not use it to estimate a compiler gain. Retain equal, last-byte, mixed
offset, invalid and differing-length regressions as well as improvements.

## Result

Apply `fd7eef925` then `001dfaede` to the baseline. The first commit
is an intermediate measurement. Its direct normalization added 112
memory holes to all 14 dynamic equal-view fixtures. The second moves
normalization into a helper reached only for distinct raw remainders,
and isolates shifted starts. Use both together. The public types,
serialization and contract selectors stay the same. The previous
checked length computation remains ahead of both new paths.

Measured on Apple M4 Max, macOS 15.3.1, rustc 1.97.1. Both revisions
use byte-identical release binaries. Figures include constructing the
test frame, decoding two independent buffers in generated Starknet
wrappers, executing the comparison, returning the encoded result and
checking it against a Python byte-string oracle. Gas is the test runner
estimate. Network fees, wall time and proving time are outside this run.

| Wrapper case | VM steps before → after | Holes | Estimated gas |
| --- | ---: | ---: | ---: |
| Packet equal 3100 | 7466 → 7460 | 13 → 13 | 812780 → 812180 |
| Packet tail mismatch 1024 | 95207 → 2156 | 30876 → 41 | 10723080 → 241170 |
| Window equal 96, offset 4 | 9787 → 1019 | 3005 → 53 | 1106170 → 115670 |
| Window equal 3100, offset 4 | 287688 → 7910 | 93135 → 53 | 32400070 → 865880 |
| Window tail mismatch 3100, offset 4 | 287655 → 6132 | 93135 → 83 | 32396700 → 685260 |
| Window equal 3100, offsets 4 and 3 | 287689 → 287688 | 93135 → 93133 | 32400170 → 32400050 |

The 1024-byte Packet tail is a partial word. A 3100-byte Packet
ends in a full word and already uses the previous shortcut. Different
offsets retain the byte fallback. Every offset 0 through 30 and every
final length appears in Window. Its two prefixes and bytes beyond the
end may differ. The 60 malformed cases intentionally violate the
append_word precondition to check for accidental dependence on hidden
high bytes. They confer no new public guarantee for invalid construction.

Against `5548d5c04`, steps decreased in 15/226 typed, 67/81 Packet,
141/159 Window and 60/60 malformed fixtures. No measured counter
regressed in these runs. Of 738 active core tests, only span equality
changed, from 2498 to 1229 steps and 217 to 85 range checks. Three
printing tests remained ignored. All 59 language and 87 Starknet
program counters were unchanged. Packet class Sierra shrank from
1519 to 1234 words. The dynamic Window class grew from 1728 to 1876
and standalone five-function CASM grew from 2449 to 2744 words.

The cumulative measurement against `c06331688` includes the preceding
chunk iterator change. Window 3100-byte equal views took 611289 → 7910
steps and last-byte mismatch 611221 → 6132. The latter is 99.68× for
this one wrapper case. There were 129 improvements, six ties and 24
regressions in 159 cases. The largest regression was 162 steps on
differently aligned early mismatches. Sierra grew from 1505 to 1876
words. These results do not establish generic 100× performance.

## Assurance boundary

Append Aligned.lean to the previous Bytes.lean. The dispatch theorem
covers arbitrary finite lists of 31-byte words, visible partial words
and shifts. It identifies the result with equality of byte lists after
dropping the invisible prefix. Equal checked lengths and offsets force
equal counts of words and final bytes. Equality of both packed chunks
is equivalent to equality of the visible bytes. The additional guard
theorems prove the checked difference and checked u32 length branches
using their emitted field and range constraints for public input sizes.

callers.py interprets the scalar control flow in stream_candidate.casm
with symbolic positions, pointers, lengths, words and callee results.
It compares all 33 traces over 312 instructions against an independent
call and return specification. The dispatch checks, each range-check
write, first-word reads, short-word calls and success or panic
continuations are included. Every single numeric operand change by
±1 in this slice was rejected or changed a trace (1310 mutations).
Direct exit frame sizes are pinned. After unknown AP changes checks
are relative to the callee output, with older AP cells inaccessible.
The check stops at the unchanged different-offset fallback. Callees
are opaque. Gas adjustments are pinned observations. This replay and
the Lean model give complementary evidence with a manual correspondence
between them. They do not verify the entire compiler or all Cairo code.

## Replay

From the challenge root, `python3 rounds/bytechunks/suffix/review.py`
checks retained controls, repetitions, hashes, Lean 4.36 and CASM.
Add `--rebuild` to regenerate static artifacts and both wrapper sweeps
using the pinned worktrees below. See the parent round for release
build instructions. The worktrees under workspace/elisionrun are
bytechunks at `5548d5c04`, suffix at `fd7eef925` and aligned at
`001dfaede`. workspace/spectrum is `c06331688`.

Use a new output directory for fresh measurements.

```sh
s=rounds/bytechunks/suffix
out=$(mktemp -d)
a=elisionrun/bytechunks
b=elisionrun/aligned
for run in one two control; do
    arm=$b
    if test "$run" = control; then arm=$a; fi
    python3 rounds/bytechunks/cases.py "$out/typed-$run.json" --baseline "$a" --candidate "$arm"
    for task in abi window malformed; do
        python3 "$s/suite.py" "$task" "$out/$task-$run.json" --candidate "$arm"
    done
    if test "$run" = control; then arm=spectrum; fi
    python3 "$s/suite.py" window "$out/cumulative-$run.json" --baseline spectrum --candidate "$arm"
done
python3 rounds/flow/core.py "$out/core.json" --baseline "$a" --candidate "$b"
python3 rounds/language/examples.py "$out/language.json" --application --baseline "$a" --candidate "$b"
```

Each targeted run uses A B B A twice and A A A A once. Each broad
suite uses one A B B A. The pilot folder retains the rejected
intermediate and a 37-row development record. The latter consists of
exploratory counters and hashes and is excluded from performance claims.
