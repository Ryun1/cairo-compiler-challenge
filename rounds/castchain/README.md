# Collapse checked conversion chains into one proof

Recorded before implementation. Use the guarded-pop compiler as
the adjacent baseline. A narrow integer produced by a checked cast
is itself sufficient evidence for every earlier cast in a strictly
nested chain of ranges. If misses all jump to the exact same place,
with no payload, intervening statements or observable effects, the
entire chain can be replaced by one check. Rebuild intermediate
witnesses that remain live through exact widening operations. Retain
different failures, partial results, signed ranges across field
boundaries and any ambiguous types. Only target existing Sierra
operations, with capability rollback. Evaluate an upper-bound guard
before a cast when the complete destination domain already meets it.

Qualify on metered readers and a generated Starknet ABI with typed
decoding and early failure, malformed signed and unsigned values,
boundary and oversized values, exposed previous widths, chained
updates, and controls with effects or distinct errors. Compare AAAA
and repeated ABBA releases plus unmodified language and core tests,
including class size, emitted constraints, panic paths, memory holes
and any costs increased by the simpler validation. Verify the rule
in Lean and independently check actual CASM and hint records. Respect
all meter and deployment limitations in the interpretation of results.

## Decision

A is `0032aa180593485bf2eb0c9581099c12a834864f` (checkpop).
B is `887a6b9a7754def709d4648ef0759691272f92bf` (castchain).
The compiler now picks the longest adjacent chain of strictly
nested primitive casts with a shared, argument-free failure jump.
A previous split is eligible only if its wide outputs are unused.
Any live intermediate result must be used after the final success
and be representable by a target-supported upcast. Signed field
conversions stay unchanged. A field residue may represent a negative
signed value. A primitive check also cannot be replaced by another
one when the two intervals overlap without containment.

The upper-bound guard extension was deferred. Unlike a typed
conversion, a checked subtraction may depend on the original hint
when a raw span's extent exceeds u32. Eliminating it without a
separate proof about its operand would conflate the two cases.

The first generated contract used the reserved name `Event` for
its ordinary result record. After the compiler rejected that
declaration, it was renamed to `Receipt` before any paired samples.

## Metered results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0,
Python 3.14.6 and Z3 4.15.4. The release pilot, AAAA, two ABBA pairs
and independent replay agree over 178 samples. All VM tests assert
return values, state or panic data. The dispatcher paths make a
generated library call in the test runner. They include serialization,
data construction and dispatch overhead.

| Workload | Steps | Gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| 513 invoice lines | 22,118 → 20,579 | 2,493,930 → 2,252,820 | 2,566 → 2,053 | 2 → 2 |
| Invoice via dispatcher | 39,674 → 38,135 | 4,418,440 → 4,177,330 | 4,109 → 3,596 | 3 → 3 |
| 512 channel records | 37,982 → 35,934 | 4,508,790 → 4,268,150 | 5,252 → 4,740 | 1,538 → 2,562 |
| Channels via dispatcher | 53,469 → 51,421 | 6,190,770 → 5,950,130 | 6,286 → 5,774 | 1,539 → 2,563 |
| Truncated channel stream | 37,968 → 35,921 | 4,507,790 → 4,267,150 | 5,250 → 4,738 | 1,542 → 2,565 |
| Malformed first channel | 73 → 75 | 9,090 → 8,620 | 4 → 4 | 11 → 7 |

Gas decreased in 131 samples, with no increases. Steps fell in
109 and rose by two in 11. Range checks fell in 78 and rose by
one in nine early failures. Holes fell in 43 and rose in 29.
For five conversions of the same field, the successful zero probe
fell from 29 to 20 steps and five to two range checks, with one
to six holes. A single primitive check can cost more on misses
than the original early rejection. The generated class shrank from
655 to 643 serialized Sierra words and 1,334 to 1,287 CASM words, with
identical ABI and selectors and a different compiled class hash.
No deployed fee, CPU time or prover performance was measured.

## Assurance

Lean checks the arbitrary chain rule, reconstruction of all prior
typed witnesses, shared continuations, field and integer bounds and
negative examples. The 15 generic or arithmetic checks and 13 typed
instances use no additional axioms beyond Lean's standard foundations.
The 146 generated boundary cases include 38 unchanged tests for
three excluded shapes. Twelve adversarial guards exercise split
limbs, partial values, mutation, panic codes and unrelated operands.

The independent decoder rebuilds CASM words and exact hint records
for eleven wrappers on each compiler. The solver checks every path
over each complete typed input domain. Honest hints must establish
all constraints and avoid traps. Every feasible choice of arbitrary
field witnesses must produce the same typed result. Checks cover the
full option payload, four widened fields, different error codes,
signed field representatives, AP-relative stack and range-check
cursor. Both negative wrappers retain exact machine words. Denying
downcast restores baseline named Sierra. Every one of 1,109 word and
64 hint mutations is detected. Mutating a live bound independently
produces counterexamples at 255 and 256 in both releases.

This checks selected actual emitted programs and the arithmetic rule.
It assumes valid typed inputs, initialized stack layout, Cairo field
and range-check semantics and the modeled supported instructions.
The Python decoder and Z3 are trusted for this check. Lean does not
verify the Rust implementation, solver, VM or all generated code.
Explicit gas introspection and out-of-gas thresholds can differ.

## Reproduction

All 123 lowering tests, workspace formatting and lowering clippy
passed. Separate comparisons of 59 language, 87 Starknet and 738
enabled corelib tests were unchanged. Three existing print tests
remain ignored. Use `python3 rounds/castchain/check.py` for local
evidence checks. The extra switches below require release libraries
for both compiler pins. New receipts require fresh output paths.

```sh
# In each pinned checkout
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/castchain/benchmark.py A rounds/castchain/emitted-A.json
python3 rounds/castchain/benchmark.py B rounds/castchain/emitted-B.json
python3 rounds/castchain/benchmark.py results rounds/castchain/results.json
python3 rounds/language/examples.py rounds/castchain/language.json --application \
  --baseline elisionrun/checkpop --candidate elisionrun/castchain
python3 rounds/flow/core.py rounds/castchain/core.json \
  --baseline elisionrun/checkpop --candidate elisionrun/castchain
python3 rounds/castchain/check.py --rebuild --focus
```
