# Different-offset byte-span comparison

Before pilot. Isolate on `001dfaede8d50f06f3d42766cc6b57bc9a507157`
with byte-identical release binaries. The remaining byte-iterator
fallback compares spans starting at different positions inside a word.
Orient one side so a shift by d in 1..15 bytes yields the target
alignment, with one optional initial partial group. Recover the top d
bytes by splitting twice, then form the shifted low bytes as a field
difference. Prove the intermediate bounds, canonical result, hidden-bit
masking and composition independently. Reject if application gains
depend on trusted field witnesses or changed public representation.

Require positive and negative tests for every offset, all shift widths,
maximum payloads, invisible prefixes, truncated ends, malformed tails,
empty and short inputs, both remainder-length carry outcomes, forward
and reversed comparison, and static size. Compare A B B A twice with
A A A A controls on generated wrappers. Check core, Starknet and language,
report regressions and compare separately to c06331688. Track Packet
and dynamic Window class sizes and the generic standalone program. Keep
aligned, equal-length and early mismatch performance visible.

## Outcome

The isolated corelib commit is `a20912f2e7eaf3b08fd94d5dd513207e97a8fb6f`.
It leaves the public layout, method signatures, wire encoding and
generated contract ABI unchanged. No target, compiler binary or VM
instruction changed. Measurements use Apple M4 Max, macOS 15.3.1,
rustc 1.97.1, Lean 4.36.0 and release tools from the parent series.
Both arms execute the same test source, including constructing the
calldata frame, decoding independent buffers through generated wrappers,
taking the slices and checking the encoded result. Gas is the Cairo
test runner estimate. Deployed fees and proving time are outside the measurement.

| Window case | Steps before → after | Memory holes | Range checks | Estimated gas |
| --- | ---: | ---: | ---: | ---: |
| Equal 1, offsets 4 and 3 | 935 → 786 | 151 → 65 | 82 → 72 | 108480 → 91820 |
| Equal 96, offsets 4 and 3 | 9790 → 1359 | 3003 → 89 | 979 → 130 | 1106450 → 157850 |
| Equal 1024, offsets 4 and 3 | 95650 → 4931 | 30841 → 89 | 9739 → 580 | 10775030 → 555550 |
| Equal 3100, offsets 4 and 3 | 287688 → 12903 | 93133 → 89 | 29329 → 1585 | 32400050 → 1443200 |
| Equal 3100, offset 4 | 7910 → 7851 | 53 → 51 | 974 → 966 | 865880 → 859110 |
| Last-byte mismatch 3100, offset 4 | 6132 → 6073 | 83 → 81 | 882 → 874 | 685260 → 678490 |

Steps decreased in 108 of 159 Window cases. The remaining 51 tied.
ABI and resource counters matched on 81 Packet cases. One of 226
typed cases improved (4812 → 1902 steps), 225 tied. All 60 ordinary
malformed-tail checks tied. Another 240 deliberately oversized pending
words were compared to canonical words in both argument orders and
all reduced steps. This tests hidden-bit robustness. The unchecked
append_word contract itself remains unchanged.

The adversarial suite checks each of the 930 ordered unequal offsets
with a match and a controlled mismatch. An additional 336 all-zero or
all-ones cases cover 1, 15, 16 and 30-byte distances, both shift
directions, truncated edges and carry boundaries. Of 2196 cases, 2195
reduced steps and all reduced holes. The all-zero one-byte comparison at
offsets 15 and 30 took 968 → 973 steps. Four one-byte extremes increased
estimated gas by up to 3320 and seven increased range checks by up to
five. A separate single-word shortcut reduced that one step regression
to 830 steps but grew Window by another 45 Sierra words and slowed
14 ordinary cases. The selected code avoids it. The 35 exploratory
pilot records include this negative result and a first loop with 11291
memory holes on the 3100-byte shift. None are used for the table.

Of 738 active core tests only span equality changed, from 1229 to 1116
steps, 85 to 77 range checks and 221 to 135 holes. Three printing tests
remained ignored. All 59 language and 87 Starknet cases matched exactly.
Window class Sierra changed from 1876 to 1859 words. Packet stayed at
1234. Generic five-function standalone CASM grew from 2744 to 2769.

The separate cumulative Window runs compare c06331688 with a20912f2e
and include both earlier byte rounds. At 3100 bytes the unequal-offset
match took 611296 → 12903 steps, the equal-offset match 611289 → 7851,
and the equal-offset last-byte mismatch 611221 → 6073 (100.65×).
The mismatch can be decided from the remainder before comparing the
interior words. This ratio is specific to that case. The 159-case suite
has 134 step improvements, six ties and 19 regressions costing up to
77 extra steps. Cumulative Window class Sierra grew 1505 → 1859 words.

## Why the comparison is exact

Let B = 256^31 and H = 256^16. Choose the orientation so 1 ≤ d ≤ 15.
For a 31-byte word w, its leading d bytes are

    floor(floor(w/H) * 256^(d+1) / H).

The inner product is below B. Subtracting the weight of this prefix
from w·256^d in the field gives the shifted remainder exactly because
the mathematical difference lies in [0,B). Adding the next prefix
concatenates two disjoint byte ranges and stays below B. The first
comparison ignores only the target prefix. Given a and b below B, the
low n bytes of a + B − b vanish exactly when those bytes agree. Padding
also discards invisible bits of a partial word, including bits above B
in a noncanonical pending field. Both streams have the same checked
length. The final comparison includes only common zero padding.

Rotate.lean builds on Bytes.lean and Aligned.lean. The byte_equality
theorem covers all finite valid layouts, arbitrary field remainders,
offsets, comparison directions, inductive scan and exhaustion.
witness_iff proves both directions of the two split constraints. The
range guards include the prime boundary where the low limb must vanish.
word.py decodes the emitted shift at offsets 2591–2668, checks both RC
templates and turns the actual modular products and cancellation into
an additional Lean theorem. All 246 single ±1 operand mutations of this
48-instruction slice were rejected or changed the recovered terms.

iteration.py replays 11 paths through 113 instructions of the emitted
pop, first-word mask and loop. It checks pointers, read order, gas and
RC flow, tails, panic propagation, early mismatch and recursion. All
454 numeric mutations were rejected or changed a trace. The caller
check treats the padded-word, shift and panic callees modularly, and
gas refunds are pinned observations. It does not connect all emitted
wrapper instructions to the Lean model. The RC template decoder and
correspondence between the list model and Cairo remain reviewable
assumptions. This is partial translation validation.

## Reproduce

From the challenge root use `python3 rounds/bytechunks/rotate/review.py`
for all retained receipts, mutations and Lean proofs. Add `--rebuild` to
regenerate named Sierra, CASM and both ordinary wrapper comparisons.
Use the release setup of the parent round, with workspace/elisionrun/rotate
at a20912f2e, workspace/elisionrun/aligned at 001dfaede and
workspace/spectrum at c06331688. For fresh ABBA repetitions and A-only
controls run the following in a new directory for results.

```sh
s=rounds/bytechunks/rotate
a=elisionrun/aligned
out=$(mktemp -d)
for run in one two control; do
    b=elisionrun/rotate
    if test "$run" = control; then b=$a; fi
    python3 "$s/../cases.py" "$out/typed-$run.json" --baseline "$a" --candidate "$b"
    for task in window abi malformed; do
        python3 "$s/../suffix/suite.py" "$task" "$out/$task-$run.json" --baseline "$a" --candidate "$b"
    done
    for task in adversarial hidden; do
        python3 "$s/boundary.py" "$task" "$out/$task-$run.json" --candidate "$b"
    done
    if test "$run" = control; then b=spectrum; fi
    python3 "$s/../suffix/suite.py" window "$out/cumulative-$run.json" --baseline spectrum --candidate "$b"
done
python3 rounds/flow/core.py "$out/core.json" --baseline "$a" --candidate elisionrun/rotate
python3 rounds/language/examples.py "$out/language.json" --application --baseline "$a" --candidate elisionrun/rotate
```
