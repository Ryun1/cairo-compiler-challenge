# Numeric formatting and quotient analysis

Starting with compiler 7778a7e5cd35ddd872431785164429f0a9b59a9e, find the
cause of the debug formatting regression seen against
f8bc09b8fd32a6452fe9d41485df1f833f7223a9. The original core test used
11,049 VM steps and 4,017 memory holes. The integrated release uses
11,152 and 4,182 respectively. Initial hypothesis is lost optimization
or extra alignment during byte extraction and integer quotient and
remainder formatting. Investigate the change by older version comparison
and isolated ordinary tasks. Improve generated code with general rules,
leaving corelib, tests and tariffs unchanged. Preserve panic ordering,
all branches including overflow and zero divisors, byte order, leading
zeros, signs and bytes outside ASCII. Require release ABBA comparisons,
a same-build control, actual corelib and language benchmarks, generated
code inspection and a bounded assurance argument or Lean proof. Preserve
adverse counters, gate on meaningfully improved user workloads.

## Isolated hypothesis

Historical `rounds/flow/runtime-core.json` and `divisor-core.json` narrow
the regression to 8d593945c → 5a8e6a2ef. Splitting an equivalent copy
of the debug test into sections suggests only the 64-byte span and its
slice got slower (108 extra steps and 165 extra holes), while the short
span saved five steps. Tuple, array and numeric sections did not change.
An existing whole-value specialization was lost around a split of a
known felt252. Investigate folding that exact constant at the original
extern regardless of its caller. Also try folding constant `NonZero`
projections, which currently hide fixed denominators such as the radix
for dynamic integer formatting. Use the existing operation-cost policy.
Evaluate base 2 through 36, invalid bases, dynamic denominators, negative
field representatives and split edge 2^128. Track the effects separately
before accepting either rule.

## Risks exposed by the broad projection pilot

The broad `NonZero` version, 76c04341b, decreases a metered checkpoint
on ABI validation. It also increases holes in unrelated success paths
and introduces several one-step core regressions. The narrower unsigned
trial reproduces the checkpoint change. Retain these failures under
`pilot`. Investigate a direct-literal rule that does not change partial
specialization of unknown payloads. Also test leaving fully specialized
callees out of line when inlining them would obscure a large elimination
in the callee from its own specialized parent. Keep all source gas
assertions unchanged and reject a policy that broadly degrades the
same consumer workloads.

## Accepted design

Compiler candidate `7649eae2d3b030991fb471c470b15759cdfaea02` applies
directly on `7778a7e5cd35ddd872431785164429f0a9b59a9e`. No changes to
corelib, gas costs, test fixtures, instructions or builtins.

* Lowering shares the semantic evaluator's canonical field split.
  Normalize a literal modulo the prime and use the original narrow or
  wide successor. The wide edge receives high then low, whereas the
  eventual u256 result stores low then high. Retain the extern for
  unknown values and incompatible signatures.
* An exact constant `NonZero<T>` really contains a value of type `T`.
  Expose that payload for primitive unsigned integers up to 128 bits,
  after checking both the generic argument and the concrete input and
  output types. The existing range pass can now use the fixed divisor,
  bound the remainder and discharge subsequent narrowing and addition.
  This does not fold a runtime check that established a nonzero witness.
* Restrict both rules to ordinary functions and specializations without
  remaining parameters. The less restrictive pilots caused regressions
  on branches that share dynamic values.
* Reserve half of the default inline budget for a specialized caller
  when its specialized callee has no remaining inputs. Respect explicit
  attributes and non-default inlining strategies. This is a profitability
  heuristic. For the long span, the callee became cheap enough to inline,
  then made the parent too large to specialize. Keeping them separate
  allows both to stay specialized. Rebuilding checks the two actual
  Sierra declarations and their remaining implicit parameters.

The historical ABBA in `historical.json` confirms the transition at
5a8e6a2ef. The isolated long span rose from 727 to 835 steps and 220 to
385 holes. The short span improved by five steps. No other isolated
section changed. During investigation a temporary trace of the rejected
projection trial showed the long `to_byte_array` estimate dropping from
681 to 67, below the default 120. The enclosing `fmt` estimate then
rose from 120 to 125, missing its specialization threshold. Five
filtered size observations remain in `pilot/trace.txt`. This is an
exploratory diagnostic. The reported counter results all use clean
release compilers without instrumentation.

## Observed resources

Apple M4 Max, 14 logical cores, macOS 15.3.1 arm64, Rust 1.97.1.
Each row compares 7778a7e5c to 7649eae2d on identical inputs. Counts
include test scaffolding. The three sections overlap the full debug test.
The 35 radix cases are separate tests of one seeded u32 value per base.
The arithmetic examples check quotient and remainder at boundary inputs,
including the maximum input and values immediately around the divisor.

| Case | VM steps | Holes | Range checks | Runner gas estimate |
|---|---:|---:|---:|---:|
| Full debug test | 11,152 → 10,552 | 4,182 → 3,910 | 900 → 842 | 1,716,150 → 1,632,950 |
| Long span | 835 → 721 | 385 → 220 | 50 → 49 | 128,540 → 108,010 |
| Short span | 866 → 660 | 401 → 346 | 30 → 19 | 147,110 → 116,180 |
| Numeric formatting section | 1,762 → 1,489 | 216 → 164 | 183 → 138 | 191,360 → 160,390 |
| Bases 2 through 36 combined | 23,326 → 18,793 | 4,117 → 3,612 | 2,610 → 1,860 | 2,552,620 → 2,041,770 |
| u128 basis points, divisor 10,000 | 190 → 129 | 49 → 1 | 30 → 18 | 26,900 → 14,060 |
| u64 seconds, divisor 60 | 171 → 129 | 49 → 1 | 24 → 18 | 24,080 → 14,060 |
| u32 unpack, divisor 256 | 171 → 129 | 49 → 1 | 24 → 18 | 24,080 → 14,060 |

The focused suites improve 47 of 63 format and conversion cases, five
of ten arithmetic cases and five of 11 debug sections including the
combined case. No adverse counter in these suites. Dynamic decimal and
hexadecimal display through the non-inlined functions was unchanged
across widths 8 through 256. The fixed-width arithmetic gains require a
visible constant divisor. Dynamic denominators, choice between distinct
divisors, signed integer edges, non-ASCII bytes and exact panic payloads
are regression checks. Standalone CASM sizes in words were 125 → 15
for three field conversions and one projection, 98 → 17 for a decimal
digit of a runtime u32, 3,476 → 1,893 for formatting a 64-byte span and
648 → 648 for runtime u64 formatting. No fee, proving-time or compiler
latency inference follows from these measurements.

The separate 146-test run passed on both builds. Eight of 87 Starknet
tests improved, all 59 standalone language workloads were unchanged and
no syscall counts changed. Ordering assertions on two constant contract
addresses fell from 283 to 31 steps. Computing selectors for three fixed
strings took 3,534 → 2,184 steps, 1,865 → 871 holes and 339 → 177 range
checks. The three Keccak syscalls and 27 bitwise operations remained.
These are savings in surrounding code with constants. No improvement to
the Keccak primitive is claimed. Struct storage write/read went from
957 to 944 steps. The ABI gas checkpoint passed unchanged and its whole
test stayed at 57,000 estimated gas.

All 738 active corelib tests passed with the same three ignored print
tests. Relative to 7778a7e5c, 45 reduced steps and runner gas, 43
reduced range checks and 33 reduced memory holes. Across this test mix
the totals fell by 25,139 steps, 3,477 range checks, 13,287 holes and
3,242,220 estimated gas. This mix counts tests equally and includes
literal-heavy assertion code. Core decimal conversion fell from 2,806 to
2,155 steps, hex from 2,332 to 1,696 and base 36 from 2,322 to 1,691.
No steps, gas or builtins increased. Three cases gained holes.

| Core test | Holes | Steps | Range checks |
|---|---:|---:|---:|
| Byte array reversal | 1,935 → 1,941 | 59,189 → 58,387 | 8,079 → 7,820 |
| Empty span slice | 84 → 85 | 361 → 340 | 18 → 12 |
| Extended GCD | 37 → 45 | 1,283 → 1,226 | 278 → 260 |

Joining the earlier selection run at the identical 7778a7e5c binary
and full 738-test counter map gives a secondary comparison against
f8bc09b8f. 100 tests took fewer steps, 101 estimated less gas and
neither counter rose on any test. This is a comparison through the
shared baseline. Only the comparison against 7778a7e5c was run directly
with the new compiler in this round.

## Verification scope

`Project.lean` proves the field split for arbitrary signed integer
representatives, including both branches and reassembly into u256.
For a 128-bit dividend and any divisor 2 through 36 it also proves exact
quotient and remainder from the three range constraints and the field
equality, without trusting the hint. Three examples exhibit false
witnesses if one constraint is dropped. The actual decimal-digit program
has a runtime u32 dividend. The proof verifies the ASCII offset, returned
success tag, padding and range-check pointer increment of that instance.
The fixed 10,000 and 256 divisor examples have differential execution
coverage only.

`validate.py` decodes the constant CASM stack and matches the exact
decimal-digit instruction schema, rejecting changed operands, opcodes,
ordering and offsets. It sends the observed constants to Lean 4.36.0.
The checks reject 37 and 140 mutations respectively. Their trust boundary
includes the Python parsers, Sierra typing, the supplied field and
range-check semantics and the mapping of that short digit program to
the constraint schema. They do not verify the optimizer implementation,
the complete Cairo VM, general inlining or full runtime formatting.

## Reproduction

The recorded comparison used two clean compiler trees under
`workspace/selection` and `workspace/elisionrun/numerals`. Lockfile,
tree, commit, binary and source fingerprints are in the receipts. Build
the release executables from each compiler checkout with
`cargo build --release --locked -p cairo-compile -p sierra-compile -p cairo-test -p tests --bench ls_reexec --bin cairo-compile --bin sierra-compile --bin cairo-test`.
The candidate passed `./scripts/rust_fmt.sh`, `./scripts/clippy.sh` with
the three modified crates selected, and 224 release library tests via
`cargo test --locked --release -p cairo-lang-compiler -p cairo-lang-lowering -p cairo-lang-semantic --lib`.
Applying its patch on a temporary index at 7778a7e5c reproduced tree
`fc6512f07d44195fa04a6286e986c09d8ec4bacc`.

From the challenge root, `python3 rounds/numerals/review.py` checks
the records, including the controls, historical comparison, earlier
pilot failures, source hashes and Lean replay. The pinned selection
checkout supplies the isolated corelib sections. Add `--rebuild` to
re-emit all four programs and compare against the logged fingerprints
and extracted programs. This mode requires the original compiler
executables and also repeats the rejected 76c04341b gas diagnostic in
a disposable project copy. See [pilot notes](pilot/README.md).

For fresh A/B/B/A runner data, use a new output directory.

```bash
out=$(mktemp -d)
opts=(--baseline selection --candidate elisionrun/numerals)
for test in examples arithmetic sections; do
    python3 "rounds/numerals/$test.py" "$out/$test.json" "${opts[@]}"
done
python3 rounds/numerals/examples.py "$out/repeat.json" "${opts[@]}"
python3 rounds/language/examples.py "$out/language.json" --application "${opts[@]}"
python3 rounds/flow/core.py "$out/core.json" "${opts[@]}"
```

Replace the candidate with `selection` for the two same-binary controls.
The focused examples run was also repeated in full. Every reported
paired measurement requires exact counter agreement between repeats.
The `split_pilot.json` core diagnostic is a single run of 4d77e365d
against a previously captured baseline. That trial increased one macro
test by four steps and increased holes in two others. Its two focused
comparisons were paired.
