# Streaming packed bytes in the standard library

Pre-run hypothesis, baseline `c06331688d5c1b677c9b4969c330dbb34461ab03`.
Byte iteration currently splits a packed word into halves and looks up
and divides by a varying power on every character. Aligning a compact
front chunk once per load could replace repeated validation and
variable shifts by a fixed split. Investigate a corelib-only change
using identical compiler binaries in each arm. Qualify it separately
from compiler transformations.

Preserve the public ByteArray, ByteSpan and iterator interface, input
and serialization layout, all offset, length and exhaustion behavior,
independent copies, mixed and reverse use, and failures. Measure any
change in iterator layout explicitly and guard ABI use. Test boundaries
and short inputs, including zero and non-ASCII bytes and malformed
public inputs where possible. Use release A B B A, A A A A, the
unchanged application and core suites, Lean, static artifact checks
and size measurements. Keep regressions and rejected pilots.

The initial streaming smoke changed a test comparing two empty slices by
+5 steps because both sides initialized empty iterators. Before retesting,
consider a separate equality shortcut. After the existing checked length
comparison, unshifted views with identical remainders and lengths can
compare their full-word spans without byte iteration. Never compare
hidden prefix bytes in shifted spans. Retain the iterator fallback.

## Standard library only

Revision `5548d5c042df06c10d34b6b8baf169a8be3a14da` changes only
`corelib/src/byte_array.cairo`. All four compiler tools have identical
digests in both arms. This experiment is independent of the compiler
change in `../bytestream`; the savings cannot be added together.

A chunk contains up to 16 big-endian bytes followed by 01 and enough
zero bytes to fill a 17-byte word. The value 2^128 means empty. A split
at bit 128 produces one byte and a low part. Multiplying the latter by
256 advances the marker. Short words use two such chunks, including
the suffix of a partially consumed word. A full word splits directly
into 15 and 16 bytes. The iterator still uses six cells, two pointers
and two pairs of scalars. Inside each private pair one felt replaces a
bounded length. The exposed ByteArray, ByteSpan and ByteSpanIter
Sierra declarations agree. The equality shortcut compares packed spans
only when the offsets are zero and the final word and length match.
Shifted or unequal tails still use the iterator.

## Results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1. Release
A B B A pairs repeated identically and A A A A controls tied for
226 typed cases and 81 independent ABI cases. All table rows include
the test wrapper. Gas is the test runner estimate. The ABI harness
invokes generated Starknet external wrappers on independently decoded
buffers and checks the return frame. No deployment, transaction fee,
real proving time or proof size was measured.

| Operation | Steps | Gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| Typed checksum, 96 bytes | 10,093 → 4,596 | 1,165,860 → 512,660 | 1,339 → 590 | 478 → 31 |
| ABI decode, checksum and echo, 96 bytes | 10,532 → 5,043 | 1,212,770 → 560,370 | 1,370 → 621 | 483 → 36 |
| ABI equality, 96 bytes | 19,298 → 575 | 2,273,150 → 62,370 | 2,432 → 47 | 6,832 → 11 |
| ABI equality, 3,100 bytes | 610,998 → 7,466 | 71,556,670 → 812,780 | 78,320 → 920 | 216,482 → 13 |

At 3,100 bytes, changing the first, middle or last byte took
5,770 → 5,573, 308,470 → 6,523 and 610,932 → 7,454 steps respectively.
The 1,024-byte last-byte mismatch took 202,029 → 95,207 due to the
unequal partial tail. Typed `match` fixtures pass the same span twice
and are not independent ABI measurements.

* Typed tests include every starting offset, zeros, marker-like data,
  high bytes, slicing and nested offsets, reversal, cloning, mixed
  iteration and collection, repeated exhaustion, round-trip serialization,
  malformed encodings and an invalid range. Steps improved in 204 cases
  and rose in ten first-byte-only cases by at most 27. Gas fell in 214
  and rose for the invalid-range panic from 8,950 to 24,410. Holes fell
  in 210 and rose in four. Range checks fell in 206 and increased in none.
* The ABI and selectors of both methods agree. Sixty ABI cases used fewer
  steps, gas and holes. Twenty-one used more, including short inputs and
  length mismatches, by at most 33 steps and 4,720 gas. Range checks
  improved in 66 and never increased. The compiled class grew from 1,233
  to 1,519 Sierra words. The standalone five-function program grew from
  1,686 to 2,449 CASM words. Inlining shifts cost to class size.
* The 59 language and 87 Starknet tests all passed. The four checksums
  improved. Keccak on a byte array took 2,184 → 2,313 steps and
  177 → 186 range checks, with gas 861,011 → 850,541 and fewer holes.
  Among 738 active core tests 13 improved in steps and gas with no
  regressions in either. Two had more holes. Three printing tests were
  ignored in both arms. Span equality fell from 24,429 to 2,498 steps,
  collection from 26,934 to 13,752 and SHA-256 byte-array hashing from
  123,828 to 64,552.

`pilots.json` keeps exploratory single runs of the common checksum in
`../bytestream/pilot.cairo`. The first streaming version saved steps
but increased padding to 3,558 holes at 96 bytes and raised gas.
Subsequent pilots varied inlining of initialization and pop, full-word
sharing, remainder conversion timing, and the power table. The selected
design uses the existing shift helper and shares the full-word split.
The separate aligned equality change is included in the qualified run.

## Verification and replay

`Bytes.lean` proves the representation bounds, suffix masking, marker
transition, arbitrary 0–31 byte words, exhaustion and aligned equality.
`full.py` decodes the emitted full-word helper, lifts its split and
affine arithmetic into Lean and checks the field and range witnesses.
It rejected or distinguished all 140 one-unit integer edits to the 28
instructions. Trust remains in the Python extractor, the mapping from
source into the model, compiler and VM. This is a local proof and
artifact check. The full control flow and library API are tested.

Use Lean 4.36.0 from the challenge root. For live checks put clean
pinned trees in `workspace/spectrum` and `workspace/elisionrun/bytechunks`,
with identical copies of release cairo-test, cairo-compile, sierra-compile
and starknet-compile in each tree. The binaries find corelib relative to
their own paths. Pinned tool digests are machine-specific. Format and
smoke checks included cairo-format on the changed module, the 55
byte_array_test cases, scripts/rust_fmt.sh and scoped Clippy for
cairo-format.

```sh
python3 rounds/bytechunks/review.py
python3 rounds/bytechunks/review.py --rebuild
out=$(mktemp -d)
candidate=elisionrun/bytechunks
python3 rounds/bytechunks/cases.py "$out/control.json" --baseline spectrum --candidate spectrum
python3 rounds/bytechunks/contracts.py "$out/abi-control.json" --candidate spectrum
for trial in one two; do
  python3 rounds/bytechunks/cases.py "$out/$trial.json" --baseline spectrum --candidate "$candidate"
  python3 rounds/bytechunks/contracts.py "$out/abi-$trial.json" --candidate "$candidate"
done
python3 rounds/language/examples.py "$out/language.json" --application --baseline spectrum --candidate "$candidate"
python3 rounds/flow/core.py "$out/core.json" --baseline spectrum --candidate "$candidate"
```
