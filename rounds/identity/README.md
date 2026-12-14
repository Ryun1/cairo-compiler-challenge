# Removing provably unobservable identity copies

Pre-pilot investigation on compiler 16be9482f. A temporary owned array
copied from a span and immediately observed through an immutable view may
have no observable writes. Inspect actual helper lowering, require a
complete pure identity loop and an unobservable mutable owner, and
preserve external calls, user clone behavior, drops, panics, snapshots,
empty data, overlap and all visible memory semantics. Never make a mutable
array alias an existing backing segment. Keep rewrites that change loop
metering behind the existing explicit policy.

Measure both release counters and representative class sizes with
controls, adversarial cuts, target rollback, broad regression gates and
machine checks for accepted loops. Record loss cases and failures too.

## Policy recorded before the first candidate

A whole copy loop removes an unbounded number of automatic withdrawals.
Expose this under a new, default-off option
`with_unmetered_identity_copy_elision(true)`. The existing bounded pair
and quad policies alone must not authorize elimination. An unmetered
program already has automatic withdrawals disabled. Keep ordinary
unmetered compilation eligible, and compare it against the unmetered
baseline. Measure the separate metered opt-in arm against normal metered
compilation. Include a deliberate visible gas and out-of-gas negative
test. Do not pool these cases or treat the opt-in as default behavior.

## Result on the adjacent compiler

Release A is `983dbfadb7f4f017b8baac9da60b152d067bf3ee`. Release B is
`3f1153add277e2e92c024165a0bb0dedfb8331bc`. All runtime results below
use an Apple M4 Max with 14 logical cores on macOS 15.3.1, Rust 1.97.1.
The host was loaded. We compare deterministic VM counters and generated
classes only. These measurements do not establish a prover speedup, a
transaction fee or an end-to-end application speedup.

The optimization recognizes lowered code by operation and data flow.
A recursive helper must pop exactly one front element, append it
unchanged and tail-call itself, returning the destination on exhaustion.
The source may be wrapped in a span and iterator. The caller must pass a
fresh empty destination and consume the returned owner only by taking a
snapshot with a dead, droppable owner. The pass substitutes the original
snapshot, preserving offsets and element order. It never aliases writable
arrays. An opt-in metered match also checks the compiler-generated charge
location, panic helper, success payload, and lack of other uses. Reject
unknown calls, manual withdrawals, custom clone behavior, and live
owners or cursors. Target policy can roll the pass back by denying
`struct_deconstruct`.

### Metered opt-in

All figures include test setup and result assertions. The broker uses
the generated library dispatcher and exercises serialization, the actual
contract entry point and deserialization, with no storage operations.
Inputs are constructed examples. The broker methods build call plans
and perform indexed lookups. They do not execute token transfers. The
lookup examples deliberately clone an immutable order book for each
selection. They represent a worst-case source pattern, including a final
out-of-bounds lookup, rather than typical traffic.

| Example | VM steps A → B | Gas estimate A → B | Range checks A → B |
|---|---:|---:|---:|
| Broker, 128 calls with three felt words | 59,188 → 50,355 | 6,342,250 → 5,423,090 | 4,631 → 4,119 |
| Broker, 32 calls with 64 words | 112,541 → 81,052 | 11,825,290 → 8,530,770 | 7,153 → 5,073 |
| Broker, 32 queries on 256 u256 values | 168,212 → 23,738 | 17,609,470 → 2,568,400 | 10,392 → 1,911 |
| Broker, 128 queries on 1,024 u256 values | 2,342,516 → 93,530 | 244,098,430 → 9,944,080 | 139,800 → 7,575 |
| Local call construction, 128 calls with three words | 17,078 → 8,245 | 1,798,450 → 879,290 | 1,296 → 784 |
| Local consumers, 1,024 u32 values | 65,753 → 34,940 | 6,862,420 → 3,637,480 | 4,103 → 2,051 |

Sixteen of 23 cases use fewer steps, range checks and estimated gas.
Ten have fewer holes. The broker's two-call `no_orders` test increases
holes from 16 to 18 and reduces steps from 1,860 to 1,647. All syscall
counts agree. Sierra class words fall from 817 to 747 and compiled
bytecode words from 1,398 to 1,244. The ABI and both external selectors
agree and both classes clear the existing compatibility check. The
compiled class hashes differ.

The ordinary, explicit-off, capability rollback, pair and quad policies
are each unchanged between compilers. All three metering tests pass
under the ordinary policy. With opt-in, `sees_charge` and
`insufficient` deliberately fail because the original charge disappears
and an underfunded operation can now succeed. `explicit_charge` passes.
These are observable changes to program behavior. Developers relying on
gas readings or exhaustion should leave the metered policy off.

### Automatic withdrawals disabled

Ordinary compilation with `--gas-disabled` improves eight of 15 local
cases, reduces holes on six and increases no counters. Constructing 128
three-word calls costs 12,020 → 6,259 steps and the local u32 consumers
cost 45,194 → 24,660. The broker requires gas-enabled syscalls. A trial
with the gas-disabled test runner exhausted syscall gas. The comparison
therefore excludes dispatcher calls in this mode.

### Evidence and boundaries

`results.json` retains counters and per-repetition hashes for A/A
followed by two ABBA blocks. The additional rollback and grouped-policy
controls were run once per revision. The linked runner is checked against
`cairo-test` itself on every local fixture in ordinary and gas-disabled
mode, and on the dispatcher in ordinary mode. `emitted-*.json` retain
source-matched named Sierra, raw Sierra digests, CASM, hints, entry PCs and
bytecode for the standalone probes. For gas-disabled recursive programs
the ordinary CLI gas solver lacks withdrawal equations, so the assembler
uses AP-change-only metadata. Metered CASM must match `sierra-compile`.

`Copy.lean` proves the admitted sequence model for arbitrary inputs,
windows, prefixes, repeated observations and two charging models. It
includes the out-of-gas counterexample and the range-check cutoffs
independent of the comparison hint. `Layouts.lean` assembles the four
entry functions, loop bodies and panic path in the kernel. The checker
reconstructs CASM words and hint coordinates independently and compares
all four metered or gas-disabled images, before and after. All 23 Lean
obligations pass with warnings treated as errors. Changing one bit in
each of 480 retained words is rejected. These checks establish the
mathematical rule and the expected bytecode of the sampled helpers. They
do not verify arbitrary Rust matcher code, the whole compiler or the VM.

### Regression gates and replay

ABBA under ordinary metered defaults left all 59 language, 87 Starknet
and 738 active corelib test counters unchanged. Three pre-existing print
tests remain ignored. The separately opted-in ABBA retained all 146
language and application counters. Two unmodified core tests changed.
`test_span_into_array` took 177 → 113 steps, 8 → 4 range checks and
18,160 → 11,480 estimated gas. `test_array_clone` took 110 → 45 steps,
6 → 2 range checks and 11,320 → 4,620 estimated gas, with memory holes
increasing from 1 to 9. This is a second tradeoff alongside the broker
no-orders case. Neither broad suite measures the frequency of the
source pattern in deployed applications.

Run `python3 rounds/identity/review.py` to check the saved receipts and
rerun Lean. With the two pinned trees under `workspace/elisionrun`,
`--rebuild` additionally relinks the artifact sidecars and recompiles
the retained programs. Use fresh output paths for regeneration. Build
each pinned revision from a clean checkout.

```sh
# In each compiler tree
cargo build --release --bin cairo-compile --bin cairo-test --bin sierra-compile --bin starknet-compile
cargo test -p cairo-lang-lowering --lib
./scripts/rust_fmt.sh --check
./scripts/clippy.sh -p cairo-lang-lowering
# At the challenge root with fresh outputs
python3 rounds/identity/run.py frameproof identity rounds/identity/results.json
python3 rounds/identity/emit.py frameproof A rounds/identity/emitted-A.json
python3 rounds/identity/emit.py identity B rounds/identity/emitted-B.json
python3 rounds/language/examples.py rounds/identity/language.json --application \
  --baseline elisionrun/frameproof --candidate elisionrun/identity
python3 rounds/flow/core.py rounds/identity/core.json \
  --baseline elisionrun/frameproof --candidate elisionrun/identity
python3 rounds/identity/broad.py frameproof identity
python3 rounds/identity/review.py --rebuild
```

Different build paths and toolchains can change binary and archive
hashes. The saved revision and release fingerprint graph are local
provenance, while the counters, class layouts and assembled images are
the cross-build comparison targets.
