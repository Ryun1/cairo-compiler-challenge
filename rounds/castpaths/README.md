# Reuse a typed proof at a checked conversion

Before pilot. Baseline `af2058f56c179ff71c60c061ea736c0134499f9f`
in workspace/certified. Check whether ordinary application records and
validation routines repeat integer conversions from a field element
that already has a typed witness, including external conversions from
signed integers and decoded Starknet addresses. Preserve public wire
types and ranges. Eliminate only with a type-correct available witness
or a proven failure arm. Keep partial and mixed-sign checks unless the
new checked operation can be proved equivalent and cheaper. Never treat
a negative field representative as a small unsigned input.

Use bytecode checks, independent numerical models and Lean, release
A B B A repetitions and A-only controls. Cover successful, rejected,
partial, joined, independent and signed-edge cases, existing core and
application suites, code size and target capability rollback. Track
step, hole, range-check and gas costs separately. Preserve negative
pilots and avoid claiming cheaper network fees or prover wall time.

## Result

Candidate `3dd0ecd12dd613045186f35d45422b6ce1439d0e` adds
`ReuseCastWitnesses` before checked arithmetic. No corelib, wire-format,
runtime, judge or VM changes. A typed witness is a real SSA operand.
It comes from a recognized embedding in the same block, or a single-entry
dominating success arm testing the identical field input. A dominating
failed conversion also rules out narrower candidates whose value set is
contained in its own. For searches through prior casts, consider at most
eight recent checks per input and fail closed if none is conclusive.

* Reuse the exact input type, including matching Starknet address or
  class-hash types. Never reinterpret one wrapper as another.
* For primitive integer endpoints, widen only by full interval containment.
  Otherwise retain a two-way checked integer cast if the backend supports it.
  This avoids the field-decomposition proof on a rejected value. Preserve
  both limbs of an unresolved split.
* Declining generic upcast disables the pass. Declining downcast keeps
  partial field checks and still permits widening. The backend sidecar
  reproduces the named Sierra from the old compiler when upcast is denied.
  Source programs may independently request these operations.

### Release observations

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, Lean 4.36.
The two workload fixtures are constructed examples. Counters include
input setup, assertions, and for the migration contract, local library
dispatch, storage and return decoding. Each dispatcher case seeds one
initial row before its named batch. The adapter exercises the standard
StorePacking implementations in memory without any storage syscall.

| Operation | Steps | Range checks | Holes | Estimated gas |
|---|---:|---:|---:|---:|
| In-memory adapter, 256 positions | 20,590 → 13,678 | 3,332 → 516 | 2 → 2 | 2,292,150 → 1,403,830 |
| In-memory adapter, one | 190 → 163 | 17 → 6 | 2 → 2 | 20,100 → 16,630 |
| In-memory adapter, empty | 79 → 79 | 3 → 3 | 2 → 2 | 8,020 → 8,020 |
| Signed i16 rejection, either side | 33 → 28 | 3 → 1 | 1 → 1 | 3,410 → 2,770 |
| Migration dispatch, 256 records | 31,807 → 27,952 | 4,128 → 2,843 | 6 → 6 | 3,727,280 → 3,251,830 |
| Migration, bad last discount | 12,214 → 10,773 | 1,558 → 1,078 | 19 → 10 | 1,573,210 → 1,395,420 |

The migration class fell from 540 to 497 Sierra words and 956 to 751
CASM words. Both arms passed the default libfunc compatibility check
and have identical ABI, entry selectors, and per-case syscall counts.
Rejections preserve the seed balance. The standalone nine-function
probe shrank from 565 to 290 CASM words. The 97 direct cast bodies
together fell from 3,024 to 1,633.

The release run used AAAA then ABBA twice, comparing all repeated
counters and class records for exact equality. Of 453 tests, 211
lowered steps and range checks, 212 lowered gas, and 202 lowered holes.
No increases. The grid tests all 12 × 12 source and target pairs under
three paths. Of the 432 groups, 72 direct, 86 success and 40 failure
groups reduced all four counters. The separate six negative controls
kept every counter. The 738 active core, 59 language and 87 Starknet
tests also retained every counter under ABBA. Three previously ignored
printing tests remain ignored.

These are local VM observations. Gas budgets and explicit gas readings
can change as costs change. No timing, fee, proof latency, network-wide
or whole-program speedup is inferred. The exploratory late pass in
`pilots.json` left the 256-record dispatch at 29,494 steps. Exposing the
witness before checked arithmetic let downstream expressions narrow,
saving another 1,542. The five-field derived decoder in `pilot.cairo`
retained its independent callee and checks. It needs separate work
on collection provenance and specialized inlining.

### Assurance and replay

`Casts.lean` checks 14 results, including signed canonical representatives
modulo the Cairo prime, containment and exclusion, success and failure
range-check obligations, and honest hint completeness. The negative
representatives cannot alias positive address values because the prime
exceeds the addressed interval plus the largest signed magnitude.
`translation.py` replays 42 unconditional, 35 single-test and 20 double-test
direct conversion functions. It checks all 172 control-flow paths, including
infeasible dishonest branch choices, requiring the expected constraints
on each, exact return tags and values, consecutive range checks and
pointer advancement. It verifies all disassembly offsets and rejects
4,796 single-token ±1 mutations. The hints are checked separately and
branch outcomes treated as untrusted. Unresolved signed-to-u128 splits
are covered by VM cases and a retained wide arm in the named probe.
The formal lemmas assume the operand domains. Neither the Rust
implementation, the textual parser, nor arbitrary caller CFGs are
machine-verified by these checks.

Run from the challenge root. The first review needs the retained
receipts and Lean. The second additionally requires the pinned release
trees and their cairo-test library fingerprints. The three runner
commands take fresh output paths.

```sh
python3 rounds/castpaths/review.py
python3 rounds/castpaths/review.py --rebuild
python3 rounds/castpaths/run.py /tmp/new-cast-results.json
python3 rounds/language/examples.py /tmp/new-cast-language.json --application --baseline certified --candidate elisionrun/castpaths
python3 rounds/flow/core.py /tmp/new-cast-core.json --baseline certified --candidate elisionrun/castpaths
```

The compiler gate used `./scripts/rust_fmt.sh --check`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0 cargo test -p cairo-lang-lowering --lib`.
All 108 tests passed, including five new lowering snapshots with IR validation.
