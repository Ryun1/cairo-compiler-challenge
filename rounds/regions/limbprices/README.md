# Checked products with one bounded factor

## Plan before implementation

Use the clean control d17d6ba682ebdc48c366627e50f845f9db4aac41.
An ordinary Cairo expression such as `count * price.into()` with
count a runtime u128 and price a u16 can overflow u128 but cannot
wrap the Cairo field. Test using the existing field product and
one checked split to implement the *entire* checked multiplication.
Reproduce panic payloads and effect ordering in every case. Preserve
existing cheaper schedules when a tighter bound already proves no
overflow. Reject unproved widths, lookalikes and incompatible targets.

Prove exactness, no wrap and overflow classification including
adversarial split witnesses. Use fixed vectors and independent
integer oracles for boundaries and control flow. Inspect emitted
bytecode for both success and overflow. Compare unchanged
`MintingCurve::yearly_mint` from the pinned staking project where
a widening storage rate multiplies a u128 square root. Keep local
storage and external call simulation separate from production
measurements. Include broad application, core, class, static
size, and earlier arithmetic controls. Report all adverse results
and use paired release runs on the same host. Keep corelib,
existing Sierra, gas schedules, VM, judge and benchmark sources
unchanged.

### Broader plan after inspecting the lowering pipeline

Use the shared guarantee verifier path after existing one-word
plans have had priority. Retain **both** live limbs when the exact
unsigned endpoint is above u128 but below 2^251. The original
branch, panic, other consumers, ordering and both result names
can thus remain unchanged. Require the existing verifier token to
have exactly one consumer later in the same block. Recheck the
canonical pair and exact SSA identities after other lowering edits.
Exercise checked and wide multiplication, partial failures,
products of two full-width words, and endpoints on both sides of
the strict 251-bit boundary. Run this in its own isolated compiler
without the dynamic quotient patch.

## Implementation

Compiler 43f3f920f2e76ef99f337bf26613fdee5333e365. An independent
git am replay reproduced tree 70a47ed30b500f046a5dfc7663d7baaddbd978fd.
The existing narrow-product optimization still runs first. When
unsigned endpoints prove the product fits 251 bits, retain a plan
for a product and a unique later guarantee verifier in one block.
After other statement edits, recheck the concrete producer and
verifier, arguments, SSA identity, order, token use and target.
Apply the edits transactionally and validate the result.

Lift both original inputs to felt252 and perform one exact field
multiplication. The existing `u128s_from_felt252` operation supplies
both limbs. Its narrow arm synthesizes high zero. Both arms feed
the original two result names and all original consumers. This
preserves checked overflow, wrapping semantics, wide results,
intervening effects and dependent arithmetic.

[Limbs.lean](Limbs.lean) proves that arbitrary valid split witnesses
are exactly the mathematical limbs, with every legal output reachable.
It also proves the original overflow classification and preservation
of dependent sequences with an arbitrary caller state. The proof
assumes the recognized bounds. The Rust recognizer and execution
engine remain trusted. [models.py](models.py) rechecks boundary
instances and tests all 65,536 witnesses for a reduced field. Six
out-of-range inputs illustrate exactly why the cap matters.

[Encode.lean](Encode.lean) reassembles all words for the six admitted
factor profiles, separately for checked and two-limb results.
[codecheck.py](codecheck.py) checks all 12 programs and hint lists
and rejects 186 changed words, offsets or strings. Both excluded
widths retained the same full assembly for both consumers. The proof
and bytecode checks are separate, without a complete CASM semantics.

## Runtime results

Apple M4 Max, macOS 15.3.1, rustc 1.97.1, existing release Sierra
and Cairo VM. The tables report deterministic per-execution counts,
including all costs inside each measured operation. Gas numbers are
runner estimates. No network or end-to-end proof was measured.

[yearly.json](yearly.json) measures the unmodified pinned
`MintingImpl::yearly_mint` ABI wrapper. The complete call includes
a staking contract dispatch and four storage reads. The external
staking contract is a deterministic local oracle. Its deployment
and state initialization occur outside the measured call. All
15 scenarios matched the independent integer square-root oracle or
the exact original overflow panic across two A B B A runs. The
largest coefficient is an intentionally out-of-policy storage test.

| Operation | Steps | Range checks | Holes | Gas |
|---|---:|---:|---:|---:|
| Minting, success with rate 213 | 237 → 222 | 39 → 31 | 21 → 27 | 147,410 → 145,410 |
| Minting, first overflow at rate 213 | 236 → 228 | 36 → 30 | 18 → 18 | 147,410 → 146,200 |
| One checked u128 × u16 | 45 → 29 | 9 → 1 | 9 → 14 | 5,830 → 4,510 |
| Its checked overflow | 49 → 39 | 9 → 3 | 1 → 1 | 5,430 → 4,110 |
| Both limbs, low result | 43 → 23 | 9 → 1 | 1 → 6 | 4,830 → 3,210 |
| Both limbs, high result | 46 → 33 | 9 → 3 | 1 → 1 | 5,130 → 3,510 |

The one-product rows include the test assertion or panic check.
Minting saved **20.5% of range checks and 6.3% of steps** on
every successful input, with six additional holes. The 162
focused tests used A/A and repeated A B B A. 127 improved in
all three of steps, range checks and gas. The other 35 retained
their resource vectors. 68 cases gained holes, two reduced them.
Steps plus holes never increased in any focused case. Treat that
sum only as a diagnostic.

The same general lowering also affects the pinned Jezero SHRiNCS
account path. Both suites ran A B B A. All syscall and bitwise
counts on validation stayed unchanged, including 4,524 SHA calls
for the SHA variant.

| Account validation | Steps | Range checks | Holes | Gas |
|---|---:|---:|---:|---:|
| BLAKE2s | 373,768 → 364,628 | 60,480 → 55,999 | 11,814 → 14,018 | 50,810,970 → 49,637,760 |
| SHA-256 | 1,493,179 → 1,484,055 | 192,912 → 188,439 | 22,046 → 24,245 | 4,106,228,189 → 4,105,057,089 |

Across the suite, 11 of 20 BLAKE2s cases and 9 of 17 SHA-256
cases improved steps, range checks and gas. Each of these cases
also increased holes. The other tests stayed unchanged.

## Deployment impact and controls

Class measurements use the original project without oracle setup.
All ten classes retained their ABI, selectors and compatibility
status. Three class hashes changed.

| Changed class | Sierra | CASM |
|---|---:|---:|
| MintingCurve | 7,608 → 7,618 | 16,951 → 16,959 |
| SHA-256 | 32,229 → 32,230 | 35,487 → 35,102 |
| BLAKE2s | 32,104 → 32,109 | 35,973 → 35,588 |

Staking, RewardSupplier, ERC20, storage maps and all three counter
classes stayed identical. The 146 application tests and 78
word-expression tests retained their counters. 19 of 172 earlier
commission tests and 3 of 109 dynamic quotient tests improved
steps, checks and gas, with 11 and 3 additional hole regressions,
respectively. The comparison uses d17d6ba68 throughout, separate
from the dynamic quotient compiler.

Four of 738 active core tests improved steps, checks and gas,
with more holes in all four. Three cover BLAKE2s, one hashes
a byte array with SHA-256. The latter ran in 58,084 steps
instead of 64,552 and used 6,506 checks instead of 9,674,
with 25,776 holes instead of 24,291. The other 734 active
tests retained all counters.

## Reproduction

From this directory run `python3 review.py` for retained receipts
and fresh Lean checks. For a fresh measurement, use clean workspace
trees named quantities and limbprices at the two revisions above.
Build the exact dependency graphs in both with the following.

```sh
export OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1
export RAYON_NUM_THREADS=1 RUST_TEST_THREADS=1
cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile
```

On a scratch checkout with new destinations and the pinned
workspace/base project, run these commands from this directory.

```sh
python3 ../../flow/staking_setup.py
python3 ../commission/link_tools.py control_links.json quantities words classes
python3 ../commission/link_tools.py links.json limbprices words classes
python3 fixtures.py control.json --baseline quantities --candidate quantities
compare_limbprices_release() { python3 "$@" --baseline quantities --candidate limbprices; }
compare_limbprices_release fixtures.py one.json
compare_limbprices_release fixtures.py two.json
compare_limbprices_release ../../language/examples.py language.json --application
compare_limbprices_release ../../language/examples.py repeat.json --application
compare_limbprices_release ../../global/compile.py classes.json
compare_limbprices_release ../commission/fixtures.py commission.json
compare_limbprices_release ../wordprices/fixtures.py wordprices.json
compare_limbprices_release ../weighted/fixtures.py weighted.json
compare_limbprices_release ../../flow/core.py core.json
python3 yearly.py --run yearly.json
python3 project_check.py --run project.json
python3 assembled.py --run assembled.json
python3 models.py models.json
python3 codecheck.py proof.json
python3 signature_links.py signature_links.json quantities limbprices
compare_limbprices_release ../../flow/signature.py signatures.json
python3 review.py
```

Compiler checks passed with `./scripts/rust_fmt.sh`,
`./scripts/clippy.sh -p cairo-lang-lowering` and
`cargo test --release --locked --lib -p cairo-lang-lowering`
(125 tests).
