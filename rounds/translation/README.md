# Translation validation for shared arithmetic outputs

Before measurement, the hypothesis is that two uses of / and % and
three uses of &, ^ and | can share a single builtin-backed invocation
when operands are identical and all outputs are routed in the correct
order. Only bitwise operands are interchangeable. A reused computation
must keep all constraints required to determine its output, including
the relation between division witnesses, the input and a nonzero divisor.
Observe the complete return sequence and final builtin pointer as well
as intermediate stores. Try deliberately altered operands, builtin
offsets, returned output order, and mutated code.

Baseline 674e76b40 (indexguards), candidate fbf9cda82 (outputs). Keep
the compiler worktrees read-only. Capture actual Sierra and assembled
CASM on straight-line snippets covering integer widths and multiple
divisors. Compare the two releases with gas checks enabled in A B B A
order. Report deterministic artifact counts separately from the runtime
measurements in rounds/outputs. No judge changes. Target an independent
Lean check of the emitted words and universal arithmetic obligations,
with explicit limitations for anything beyond this scope.

## Findings

[The retained evidence](receipt.json) includes every source, Sierra text,
CASM text, assembled word, hint record, compiler tree, compiler binary digest
and linked dependency digest. On an Apple M4 Max, 14 logical cores, macOS
15.3.1, Rust 1.97.1 and Lean 4.36.0, two separate A B B A captures matched
exactly. One Rayon thread. Each row counts complete standalone functions
compiled separately. A and B use the following revisions.

* A is `674e76b401ae3aafb5fa064624e951f6ff86075e`.
* B is `fbf9cda8207660f167c57b81429b8d4ded5a5fe5`.

| Source family | Functions | Relevant Sierra invocations per function A → B | CASM words per function A → B | Builtin cells per function A → B |
| --- | ---: | ---: | ---: | ---: |
| `x / d, x % d`, each of 3, 17, 251 on u8 through u128 | 15 | 2 → 1 | 23 → 15 | RangeCheck 6 → 3 |
| Two safe divmods with a NonZero runtime divisor, u8 through u64 | 4 | 2 → 1 | 21 → 13 | RangeCheck 6 → 3 |
| `x & y, y ^ x, x \| y`, u8 through u128 | 5 | 3 → 1 | 12 → 8 | Bitwise 15 → 5 |

Altogether 53 → 24 related invocations and 489 → 317 words. There are
five distinct bytecode images per compiler. Widths with identical words
share a Lean certificate after an exact equality check. Every function
gets its own typed Sierra replay. These static counts carry no execution
time or end-to-end proving claim.

## Assurance boundary

* [capture.py](capture.py) follows the Cargo dependencies of each installed
  release sierra-compile binary by cryptographic file digest and Cargo
  fingerprint. The [Rust extractor](assemble.rs) invokes the same gas-checked
  Sierra compilation API and requires exact agreement with the CLI's
  CASM text. [assembly.py](assembly.py) independently reassembles that text
  and compares all encoded words and hint positions.
* [sierra.py](sierra.py) replays the subset of Sierra used here as typed
  linear values. It checks operation identity, divisor types, operand order,
  drops, duplicates, construction, stores, the success tag when present,
  and every result including the threaded builtin. The source-to-symbolic
  specification is reviewed manually. Sierra parsing and replay are Python
  checks outside the proof kernel.
* [Functions.lean](Functions.lean) decodes exact instruction words using the
  [register model](../validation/Translation.lean) and [constant division
  semantics](../division/Division.lean). For accepted division programs and
  all well-typed inputs the result relation is equivalent to returning
  the specified quotient, remainder, optional success tag and pointer
  increment. The proof constructs a satisfying scratch memory and shows
  arbitrary witnesses passing the checks have those outputs. For the
  dynamic u8 through u64 variant it proves the gap and reconstruction
  equations determine the result without field wrap. The bitwise theorem
  interprets each builtin record as `x,y,and,xor,or` and proves returned
  values, widths, input bounds and the exact final pointer increment.
* [review.py](review.py) builds ten kernel-checked proofs for the ten images.
  It also rejects 366 malformed word sequences in Lean, flipping bits 0
  and 63 at every position, dropping or appending a return, and swapping
  returned output sources. Another 230 negative checks in Python cover
  changed AP increments, changed or removed hints, reversed result fields
  and duplicate linear uses. The proof does not trust the division hint
  values to be correct.
* The abstract semantics assume a valid call frame, fresh disjoint
  scratch, return and builtin cells, and standard range-check and bitwise
  behavior. They project out write-only temporary cells and preserve the
  builtin pointer as a base plus an increment. No proof of the CPU, memory
  model, Cairo frontend, generic compiler pass, arbitrary control flow, gas,
  runtime u128 divisors or global class semantics is implied.

## Replay

From the challenge checkout, the first command needs Python and Lean only.
For the second, use the clean release worktrees and target directories in
the [outputs experiment](../outputs/README.md). A byte-exact rebuild
requires the original toolchain, machine metadata and release artifacts.
For an independent host capture, choose a fresh path and compare programs
separately from host and binary metadata.

```sh
python3 rounds/translation/review.py
python3 rounds/translation/review.py --rebuild
mkdir -p workspace/translationrun
python3 rounds/translation/capture.py workspace/translationrun/independent.json
```
