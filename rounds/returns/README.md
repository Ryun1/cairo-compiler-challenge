# Demand-driven internal return types

Before measurement, compare to perf/aggregate-ranges at
9956de4c06f1089fd0064e155ba907b687d17023. Hypothesis: callers can avoid
checking values returned by real non-inlined helpers when all exits
supply typed non-wrapping evidence. Include transitive calls, different
widths, field operations and literals, mutable arguments, a remaining
partial conversion and an unbounded alternative. Reject recursive
cycles, panic wrappers and coupons. Keep the publicly callable function
and avoid reordering any effects. Use the existing target capabilities
and size-policy switch. Watch for duplicated helpers on mixed paths.

Compare runner counters on ABBA trials with A/A and repeat, unmodified
Starknet tests, corelib and signature validation. Check class interfaces,
sizes, staking artifacts, the layout invariant in Lean and actual emitted
CASM. Preserve unchanged or worse outcomes. No VM, tariff or judge changes.

## Deployment choice follow-up

The initial class run reduced CASM on every fixture using a narrow
return but increased serialized Sierra on chain_narrow, chain_both,
shared_both and full_both. Before checking the CLI expect the size-aware
policy to preserve the original for these four tradeoffs and select
specialized output on all six strict improvements. Check the chain_narrow
class again with the tighter CASM limit and one word below it.

## Contract dispatch hypothesis

Also measure a new contract exercising ordinary helper selection, without
an inline annotation. A delivery zone chooses a base rate or a caller
supplied fallback. Add the per-delivery surcharge, check that each bill
fits u32 and retain a checked cumulative u64 storage balance. Expect any
benefit to scale with deliveries if the compiler retains the rate helper.
Use full library dispatch, an A/A control, ABBA, repeat, readback, calldata
and a compiled class comparison. Include every zone and fallback boundaries.

## Results

Candidate perf/return-ranges at `2ffdb73ccf5ebe2a3b49bfd6d74fc66475a25b7e`.
Replaying the patch against the previous compiler reproduced tree
`c36ad94f4394d360e6576088e46a12556d43ff03`. The compiler can generate one
private alternative per acyclic helper. It requires a bounded unsigned
result on every exit and a use for that bound downstream. A widening cast
can still restore the original type. The new flag on SpecializedFunction
requires updating Rust struct literals in clients of that compiler API.

All runner comparisons used release builds on an Apple M4 Max (14 logical
cores), macOS 15.3.1, Rust 1.97.1, Lean 4.36.0 and one Rayon thread.
A B B A interleaving gave identical counters within each arm. The A/A
control agreed and the two focused comparisons agreed. Numbers include
assertions and the test harness. Gas is the local runner estimate. No
network fees, proof generation or wall-clock performance were measured.

### Billing contract

This is a constructed example. The first delivery exercises the maximum
fallback and surcharge. A second call charges zero, one or 64 more items.
The final call reads the balance, which was 167674 for the largest test.
All runs used three library calls, three storage reads and two writes.

| Total deliveries | Steps A → B | Estimated gas A → B | Range checks A → B |
| ---: | ---: | ---: | ---: |
| 1 | 487 → 481 | 310120 → 309380 | 36 → 34 |
| 2 | 627 → 615 | 326090 → 324610 | 53 → 49 |
| 65 | 9411 → 9021 | 1332200 → 1284100 | 1124 → 994 |

These three observations each save six steps, two range checks and 740
estimated gas units per delivery. Memory holes were unchanged. Compiled
bytecode fell from 861 to 814 words. Serialized Sierra stayed at 501 words.
The ABI and ordered selectors matched. The compiled class hash changed.
The debug listings show both versions still call rate. Only B uses the
narrow result and bounded addition with u16. The A/A and repeated A/B
comparisons cover both contract compilation and dispatch.

### Focused cases and controls

The first seven cases each use 64 vectors with Python expectations and
retained calls. The loop runs 256 iterations. Nine of eleven tests saved
gas including a mixed control. Both expected panics had unchanged
resources and payloads. A helper with a fully unrestricted alternative
gave identical CASM.

| Case | Steps A → B | Estimated gas A → B | Range checks A → B |
| --- | ---: | ---: | ---: |
| Direct | 1606 → 966 | 227060 → 96500 | 128 → 0 |
| Branch | 2115 → 1475 | 277960 → 147400 | 128 → 0 |
| Two calls | 1796 → 1348 | 282540 → 134700 | 128 → 0 |
| Mutable log | 8132 → 7748 | 927660 → 792620 | 384 → 256 |
| Shared wide use | 1793 → 1345 | 282240 → 134400 | 128 → 0 |
| Partial conversion | 1757 → 1513 | 206540 → 159180 | 157 → 64 |
| Full u128 | 1729 → 1409 | 295040 → 140800 | 64 → 0 |
| Loop | 12186 → 10394 | 1361720 → 1146680 | 2046 → 1534 |

All ten additional classes with narrow uses saved CASM. The five wide
controls stayed identical. Sierra grew on four classes by 8, 21, 3 and
2 words respectively in the order above. The size-aware CLI chose A on
those four and B on the six strict improvements. It switched to B under
a 193-word CASM limit for chain_narrow and rejected both at 192 words.

No resource changes across 738 corelib tests, 87 Starknet tests or 37
SHRiNCS tests including SHA-256 and BLAKE2s validation. Both signature
receipts agreed byte for byte. All seven existing class records matched,
including ERC20, storage maps and both signature contracts. Staking
canonical Sierra and CASM digests matched. There is no demonstrated
speedup on those existing applications from this change.

### Assurance boundary

Returns.lean proves that merging typed exits and restoring the wider
value preserves an arbitrary continuation, including extra results and
the original trace. It assumes sound bounds at each exit. Programs.lean
checks six complete optimized listings against explicit source formulas
over the typed input domains. Lean recomputes the textual instructions
and offsets. Six corruptions of control flow, constants, operands or
writes each have a concrete kernel-checked counterexample. The partial
conversion is tested dynamically. Tariff.lean separately proves the
price bound and equivalence of checked accumulation and final writes
for arbitrary lists, including overflow, in a source model.

The decoder, source specifications, call layouts, typed inputs, compiler
integration and VM remain trusted. The interpreter uses fixed frame
sizes, typed pointer operations and a write log. It covers the instruction
subset in those six fixtures. The billing class has no full bytecode proof.
Gas exhaustion, general memory semantics and arbitrary compiler outputs
remain outside these theorems.

## Reproduction

Run `python3 rounds/returns/review.py` from the challenge root for saved
receipts and fresh Lean checks, and `python3 -m unittest discover -s tests`
for challenge tests. For fresh measurements use the flow setup, workspace/base
and adjacent Jezero checkout from rounds/affine, with workspace/aggregate and
workspace/returns at A and B respectively. The class drivers use the
pinned Jezero commit recorded in classes.json and sig.json.

```sh
set -e
python3 rounds/flow/staking_setup.py
for tree in aggregate returns; do
  (cd workspace/$tree && cargo build --release --locked -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec -p starknet-compile --bin starknet-compile)
  for driver in classes signature staking; do
    python3 rounds/flow/link.py workspace/$tree workspace/$tree-$driver $driver.rs
  done
done
out=$(mktemp -d "$PWD/results/returns.XXXXXX")
python3 rounds/returns/bench_returns.py "$out/control.json" --baseline aggregate --candidate aggregate
python3 rounds/returns/bench_returns.py "$out/one.json" --baseline aggregate --candidate returns --application
python3 rounds/returns/bench_returns.py "$out/two.json" --baseline aggregate --candidate returns
python3 rounds/flow/core.py "$out/core.json" --baseline aggregate --candidate returns
python3 rounds/flow/signature.py "$out/sig.json" --baseline aggregate --candidate returns
python3 rounds/flow/signature.py "$out/sig2.json" --baseline aggregate --candidate returns
python3 rounds/global/compile.py "$out/classes.json" --baseline aggregate --candidate returns
python3 rounds/returns/translation.py "$out/translation.json"
python3 rounds/returns/consumer.py "$out/staking.json"
python3 rounds/returns/sizes.py "$out/sizes.json"
python3 rounds/returns/compact.py "$out/compact.json"
python3 rounds/returns/contract.py "$out/tariff.json"
python3 rounds/returns/inspect_tariff.py "$out/inspection.json"
python3 rounds/returns/review.py "$out"
```
