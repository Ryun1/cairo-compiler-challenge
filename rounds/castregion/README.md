# Interleaved scalar validation in typed records

Pre-implementation hypothesis. Region analysis can prove common-failure
nested casts independent across fields. A later, narrower test can replace
an earlier one when they select the very same failure target, all crossed
instructions are explicitly pure and total, all uses are accounted for
and no earlier failure can expose a different result. Never infer an
unchecked length or silently drop mutable cursors. Keep recognition
bounded for compiler cost. Require existing target capabilities and
qualify changes relative to the adjacent-cast compiler. Include independent
malformed fields, empty and partial records, differing failures, effects,
mixed widths, multiple returned witnesses and branch rollback controls.
Check a real Serde and Starknet boundary with repeated release samples,
paired standard suites, Lean and independent inspection of emitted code.

## Decision

A is `887a6b9a7754def709d4648ef0759691272f92bf` (castchain).
B is `e7cdd95e74e0a938e307aa14aace31d69890d495` (castregion).
The checker follows at most 16 successful edges per dependent cast.
Each dependent conversion strictly reduces a primitive interval.
It can pass other canonical checked conversions and immutable pops
whose failure is identical, including the same empty argument list.
A pop must yield a felt whose exact unbox and desnap feed a scalar
conversion. No other statements, cursor observations, changed input,
joins or effects may be crossed. Move the strongest predicate to the
first check and retain the intervening work. Reconstruct previously
live values only when needed after the full success path.

The first pilot allowed a single interleaved narrowing after a field
to u128 split. Its 19 cases with two such fields all cost 170 extra
gas. `rejected.json` and `rejected-pins.json` preserve that pilot,
compiler file and executable hashes. That checkout differed from B
only by omitting the `split` local and using `if prior.is_empty()` at
the cost guard. A split already consumes one range check on success.
With one more cast the total can equal that of a direct field cast.
B leaves this separated two-stage case unchanged. Longer interleaved
chains can remove additional range checks. The preexisting adjacent
path is unchanged.

## Metered results

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.0,
Python 3.14.6 and Z3 4.15.4. The selected pilot, AAAA, two ABBA pairs
and separate rebuild agree. The 305 focused tests comprise 273 paired
boundary cases, 12 failure and effect checks, ten reader and ten
generated Starknet dispatcher cases with exact asserted outcomes.

| Workload | Steps | Gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| 513 invoice lines | 28,272 → 25,194 | 3,181,150 → 2,801,530 | 3,592 → 2,566 | 2 → 2 |
| Invoice via dispatcher | 51,985 → 48,907 | 5,757,270 → 5,377,650 | 5,648 → 4,622 | 3 → 3 |
| 512 four-field channel records | 51,934 → 47,838 | 5,878,390 → 5,601,910 | 8,324 → 6,788 | 2 → 1,538 |
| Channels via dispatcher | 82,781 → 78,685 | 9,168,050 → 8,891,570 | 10,382 → 8,846 | 3 → 1,539 |
| Truncated channel stream | 51,912 → 47,824 | 5,877,390 → 5,600,910 | 8,319 → 6,786 | 12 → 1,542 |
| Bad first field | 104 → 81 | 11,940 → 11,400 | 9 → 4 | 7 → 18 |
| Reused intermediates | 101 → 73 | 11,450 → 8,120 | 14 → 5 | 3 → 3 |

201 tests used less estimated gas and none used more. Steps fell in
156 and rose in seven. Range checks fell in 137 and rose in five.
All increased step or range-check counts came from malformed input
in the longer split chain. Holes fell in 65 and rose in 36.
The dispatcher class shrank from 739 to 723 serialized Sierra words and
1,556 to 1,476 CASM words. Its ABI and selectors are unchanged.
Its compiled hash differs. Measurements include data construction,
serialization, and dispatch in the relevant tests. No statement about
deployed fees, CPU time or proving speed follows from these results.

## Assurance

The 32 Lean checks include the 15 chain obligations, six new generic
lemmas or counterexamples and 11 typed instances. A pure intervening
computation may itself fail. The same continuation must be taken.
The record theorem includes the residual cursor of an arbitrary
partial reader. Separate counterexamples demonstrate the consequences
of distinct errors and observable cursor movement.

The independent CASM replay decodes all words and hints for eight
wrappers on each release, rejects 1,368 word and 72 hint mutations,
and produces counterexamples at 255 and 256 when a live bound is
changed. It checks complete two-input domains for signed and unsigned
values, honest and arbitrary witnesses, error precedence and widened
intermediate results. The snapshot pair wrappers cover both front
and back pops. Length is symbolic from zero to one less than the
field prime. Each dereference must be proved inside the window before
the load, in exact order. The solver checks the tag, all payload cells,
the actual residual pointers and the updated range-check cursor.
The distinct error wrapper retains identical machine words. Denying
downcast restores baseline named Sierra.

These proofs concern the arithmetic model and selected instruction
streams. They assume typed inputs, valid initial stack, memory and
builtin pointers and the modeled Cairo semantics. Python and Z3 are
trusted for the machine-code checks. They do not establish correctness
of the complete Rust implementation, solver, VM or all emitted programs.
Explicit gas observations and out-of-gas thresholds may differ.

## Reproduction

All 123 lowering tests, workspace formatting and lowering clippy
passed. Separate paired comparisons covered 59 language, 87 Starknet
and 738 enabled corelib cases with unchanged VM counters. The three
preexisting ignored print tests remain ignored. Use
`python3 rounds/castregion/check.py` for receipt replay.
The extra switches below require release libraries for both pins.
Use fresh paths when regenerating evidence.

```sh
# In each pinned checkout
cargo build --release --bin cairo-test --bin cairo-compile --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root
python3 rounds/castregion/benchmark.py A rounds/castregion/emitted-A.json
python3 rounds/castregion/benchmark.py B rounds/castregion/emitted-B.json
python3 rounds/castregion/benchmark.py results rounds/castregion/results.json
python3 rounds/language/examples.py rounds/castregion/language.json --application \
  --baseline elisionrun/castchain --candidate elisionrun/castregion
python3 rounds/flow/core.py rounds/castregion/core.json \
  --baseline elisionrun/castchain --candidate elisionrun/castregion
python3 rounds/castregion/check.py --rebuild --focus
```
