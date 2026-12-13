# Integrated representation selection

Starting from 9a084da44 including reviewed golden changes, combine
the runtime product pass 27aaeb132 with u128 subtotal planning f6ee2fd67
and 7c2dd2c33. Preregister the cumulative comparisons with the previous
compiler f8bc09b8f. The mixed-price, runtime divisor and broad addition
workloads should benefit. Preserve every negative case, in particular
field aliases, zero divisors, out-of-order effects and possible u256
overflow. Inspect changes on all core, Starknet, signature and ordinary
language cases and the seven compiled classes. Do not include opt-in
loop or CASM experiments. Require a combined Rust integration gate and
repeat the focused, ordinary, and signature ABBA runs.

## Findings

Apple M4 Max, release ABBA, one Rayon thread. The two complete repeats
of 49 product, 82 u128 arithmetic, 146 language and Starknet, and
37 account cases agreed. The 738 active core tests and seven class
comparisons used one ABBA. Outside the two focused suites every
counter and artifact matched the [first joint gate](../integration).
The 445 Rust tests passed together on 7778a7e5c, including the refreshed
Starknet and end-to-end fixtures.

| Measurement | Earlier fork | Combined |
|---|---:|---:|
| 96 quantity × price / 10,000 lines, steps | 17,784 | 3,393 |
| Same, range checks | 4,511 | 480 |
| Same, holes | 382 | 190 |
| Same, estimated gas | 2,116,120 | 374,690 |
| Nine products with zero high limbs, range checks | 261 | 0 |
| 24 full-width sixteen-term sums, steps | 1,758 | 1,086 |
| Same, range checks | 360 | 24 |
| Same, holes | 241 | 313 |

42 product and 56 sum cases reduced estimated gas. No estimates rose.
Two product cases gained holes including chained divisions 1 → 81.
For the wider sums seven cases gained holes, 15 used extra steps and
six used additional range checks, all step and check increases on
early errors. The machine-checked arithmetic arguments for the rules
live in [products](../elision/products) and [wide regions](../regions/wide).
They do not certify the combination or prove end-to-end prover savings.

Run `python3 rounds/selection/review.py` to verify the comparisons.
For fresh ABBA data follow the integration commands with candidate
selection, replacing the staking and Scarb runs by the two independent
focused runners `rounds/elision/products/bench_products.py` and
`rounds/regions/wide/fixtures.py` with fresh output paths,
`--baseline previous --candidate selection`. Use the same flags for
the language, account, class and core comparisons.
