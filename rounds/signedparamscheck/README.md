# Checking signed specialization at helper boundaries

## Scope before comparison

Use the immutable programs in `rounds/signedparams/images.json`,
c06331688 to 5de351274, and the non-inlined calculations described in
`rounds/signedparams/regions.py`. The expected change is a private
function variant receiving more precise types. Its callers should keep
their parameter order, signed representation, panic behavior and
observable result tuples. Distinguish mixed-width, root, nested and
explicitly excluded controls. Check real Sierra signatures, reachable
call targets, assembly and hints on both sides. Include cases where
calculation from even narrow values can overflow, where a wide helper
remains live, and where specializing increases standalone code size.

Record costs in the measured scope. Report any coverage gaps and do
not extrapolate helper numbers to transactions or prover time.

### Extended scope before capture

The retained narrow callers cover i8 → i32, i16 → i64 and i32 → i128.
Also compile the same six calculations with half-width arguments so
that the final sum of two individually safe products can equal exactly
2^(k−1) and must panic. A further variant retains a wide first argument,
exposing both early and late failures. Preserve the full helper as a
separate root in each program and capture A B B A on the same host.

## Findings

All nine ordinary narrow paths lost all checks. Each retained its wide
helper and added a private copy. Three inline(never) controls remained
byte-for-byte identical. Every original wide function, including those
independently called from mixed programs, retained identical words and
hints after resolving relative call destinations.

Representative input (7, 5, −13, 17) starts at the apply wrapper's
typed frame and runs to its final return. Counts come from independent
sealed-word replay. Words include the entire standalone source with the
original wide function. All programs have four parameters and six outputs.

| Input → result | Instructions | RC cells | Standalone words |
|---|---:|---:|---:|
| i8 → i32 or i16 → i64 | 107 → 23 | 30 → 0 | 756 → 773 |
| i32 → i128 | 649 → 28 | 141 → 0 | 954 → 976 |
| i16 → i32 or i32 → i64 | 107 → 38 | 30 → 4 | 756 → 868 |
| i64 → i128 | 649 → 39 | 141 → 2 | 954 → 1,065 |
| First input wide, remainder half-width, i32 or i64 | 107 → 92 | 30 → 24 | 756 → 1,216 |
| First input wide, remainder half-width, i128 | 649 → 330 | 141 → 69 | 954 → 1,414 |

An additional full-width wrapper adds eight words on both arms. The
one-wide-first case is an important cost-model control. An extra 460
words buy just 15 instructions on this successful i32/i64 example.

For half-width signed inputs, setting all four values to their minimum
makes the last sum exactly one above the largest representable result.
Each width preserved that final overflow, after every earlier operation
succeeded. Both of the last two additions retain checks. The preceding
`(a*b - c*d) + c*d` cannot overflow once its original product and
difference have succeeded, by `Params.cancels`. A future optimization
must still preserve the difference's potential earlier panic.

## Assurance boundary

* The Rust driver records actual assembled offsets for every Sierra
  function. It reproduced all retained words, hints and CASM. The Python
  checker matches typed argument and return declarations, statement
  indices, exact call destinations and parameter order, branch containment,
  arithmetic checks and relocated wide bodies.
* The Lean checker reconstructs all 42 wrapper bodies including their
  relative call immediates. It decodes all 177 words in the nine fully
  specialized arithmetic bodies. Kernel evaluation verifies all temporary
  bounds and complete seven-cell success frames. The generic proof
  connects decoded expressions to integer evaluation modulo the field,
  including uniquely solved subtraction. The bounds cover every source
  intermediate represented in those frames, including repeated products.
* Independent execution matched 26,523 paired entries. Of these, 6,120
  exercised pure variants, 2,040 half-width, 2,043 one-wide-first,
  2,040 excluded and 14,280 wide entries. The oracle compared every RC
  cell, branch hint, return slot and exact panic. There were 12,096 panic
  pairs including all five labels on each wide entry. All 7,456 malformed
  arithmetic witness trials were rejected. 60 routing, frame or label
  edits failed structural checks. All 69 substituted products in pure
  variants produced wrong results.
* All 168 instructions in the nine pure bodies were reached. In partial
  variants the corresponding coverage was 142/220 for half-width and
  664/828 for one-wide-first. Partial arithmetic and older checked paths
  use finite replay and structure checks. The Lean straight-line result
  does not extend to those callers. The source association, Sierra
  metadata, interpreter, and decoder-to-VM correspondence remain trusted.
  No complete Rust compiler, transaction or proof cost claim follows.

## Reproduce

Run `python3 rounds/signedparamscheck/validate_params.py` from the
challenge root. It requires Python 3.14 and Lean 4.36.0. The retained
ordinary images live in `../signedparams/images.json` beside this round,
with fresh maps in `entries.json`. Additional sources and raw images are
in `edges.json`. The latter were captured in A B B A order and recaptured
with matching receipts. Metadata and assemblies were checked twice for
all 36 images. The host was Apple M4 Max, macOS 15.3.1, rustc 1.97.1.
Use `--rebuild` with the named clean worktrees, original release libraries
and CLIs to repeat the metadata extraction and the six additional builds.
