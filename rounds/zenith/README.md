# Compose read planning, arithmetic bounds and weighted quotients

Before measurement. Extend solstice with private zero-origin for-loop
cursors and trip bounds, coefficient fusion, statement scheduling,
grouped immutable reads, unused payload removal and runtime denominators.
Preserve standard Sierra primitives, accounting and protocol semantics.
Compare repeated identical inputs on identical host and compiler settings
with direct links to the previous integrated release and the standalone
measurements. Check previous contract and language workloads, corelib,
the compiler, reader failures, empty and unequal inputs, repeated totals,
price calculations, short inputs and negative controls. Inspect actual
class output and report increases in code size, holes and operations as
well as improvements. Check Scarb edits and fresh builds separately from
VM resources. Do not extrapolate changes in resource counts to prover time.

Before comparisons. Include sparse reads after contiguous reads and
the limbprices checked multiplication. Run the existing late
arithmetic reorder before window fusion. Keep the shared product
capability. If slice exposure changes the graph, defer product
splits to the existing single recomputation pass. Never apply a
recorded split to a graph that has undergone slice specialization.

Additional boundary before dispatch. Run the two existing independent
drivers for get_stakers and yearly_mint on these exact paired pins with
the same synthetic checkpoints and oracle interfaces. Compare every
result and failure with the isolated runs, preserving setup, calldata
and effects. Report resource interactions between optimizations.

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread.
Solstice 929846111 → zenith 077c9d25b, same-code control and
two matching A/B/B/A comparisons. The 38 shared suites (20,635
cases) have 100 step reductions, 20 gas and range-check reductions
and no increases in those three quantities. Holes rise on 91.
The five new suites (911 cases) have 555 step and gas reductions,
17 step and 19 gas increases. Range checks decrease on 514 and
increase on 18. Holes increase on 183, by as many as 510. Four
of 738 corelib checks use fewer steps, gas and range checks with
more holes.

| Starknet entry point | Steps | Range checks | Runner gas | Holes |
|---|---:|---:|---:|---:|
| get_stakers, 64 paired entries | 93,609 → 84,905 | 9,374 → 6,942 | 41,703,940 → 40,848,260 | 17,657 → 19,193 |
| yearly_mint, regular input | 237 → 222 | 39 → 31 | 147,410 → 145,410 | 21 → 27 |

These execute the original ABI wrappers on a simulated ledger with
a supplied oracle. Both match the isolated candidate counters. The
staking project grows by 40 statements to 84,156. The independently
measured spanproof and dynamic inputs keep the preceding counters.

## Cumulative comparison with f8bc09b8f

The 87 unmodified contract cases retain 178,357 → 168,211 steps and
66,304,084 → 64,989,194 estimated gas. The 59 language examples
retain 82,832 → 59,116 steps and 9,270,610 → 6,463,870 gas, with
two step increases. Neither group improves further over solstice.
ERC20 transfer retains 350 → 308 incremental steps, 27 → 21 range
checks and 256,360 → 243,620 gas.

The same SHRiNCS validation workload with SHA-256 measures
3,125,359 → 1,484,055 steps and 4,340,622,515 → 4,105,057,089
estimated gas. With BLAKE2s this is 462,057 → 364,628 steps
and 61,744,950 → 49,637,760 estimated gas. Both account classes
shed another 385 CASM words versus solstice. Both accounts and
ERC20 change class hashes versus the early compiler. The seven
checked ABIs are preserved. These are execution-resource results,
with no proving-time measurement.

## Build and adoption checks

All 144 fresh edit outputs and all 120 diagnostic states agree,
including 78 malformed inputs. Median warm time was 73.8 → 71.9 ms,
five wins out of twelve. The same-code medians were 95.0 and 95.7 ms.
Scarb with the earlier f8bc09b8f control took 629 → 624 ms fresh
and 227 → 229 ms on edit for one thread, 458 → 468 and 227 → 236 ms
for four threads, eight ABBA cycles. Repeated artifacts matched
within each arm. The busy host and mixed timings support no general
build speed claim.

Formatting, scoped Clippy and 112 examples and integration tests
passed. Of 625 library tests one stale two-strategy assertion
failed. The separate test-only [productcheck](../productcheck/README.md)
correction passes all 625. The original comparison keeps its pin.
Applying combined.patch to a separate git index at 929846111
reproduced tree 02900be9122e297731fff4e34f3c5b232f1a2f3f.

Replay with Python 3.14 from the challenge root.

```sh
for script in review spans staking editor consumer; do
    python3 rounds/zenith/$script.py
done
python3 rounds/zenith/contracts.py ledger
python3 rounds/zenith/contracts.py yearly
```

Fresh paired runs use the upstream scripts and order documented
in meridian with solstice and zenith as release directories,
including new suites listed in review.py. For ledger and yearly
add --capture on an empty destination with both releases available.
The cumulative classes, signature, transfer, Scarb and staking
comparisons retain their original controls.
