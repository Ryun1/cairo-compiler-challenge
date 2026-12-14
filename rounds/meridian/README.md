# Combine path reasoning, typed spans and compiler allocation work

Before measurement. Compare the integrated application build against
a34e53e08846f0c69c2657983905ac0af464baf0. Include its reviewed test-only
snapshot follow-up. Combine comparison guards through joins and
opposite inequalities, common-operand bounds for mixed arithmetic,
the subspan and dynamic split proofs, sibling indexing and owned
block rebuilding. Reuse the fast integrated dominator implementation.
Keep the isolated translation experiment on a separate branch.

Check that local range and order proofs survive inlining, specialization
and changes to array state. Cover ordinary code, negative cases,
whole contracts, original Starknet programs and corelib. Test long
editor sessions and compare the parsed and lowered programs with
fresh builds. Exercise Scarb as a consumer. Verify identical per-arm
counter vectors across repeated ABBA trials, a same-code control and
the preceding integrated release. Compare standalone gains only when
inputs are identical. Preserve all increases, any ABI or hash changes,
test failures and the scope of machine verification. No proving claim.

## Results

The integrated compiler at 482fea4d1d22856919776b4846aa75bc0b1a82f9
was built in release mode on Apple M4 Max, macOS 15.3.1, Rust 1.97.1.
Two ABBA trials using one Rayon thread returned identical measurements
in each of 32 suites, with the 146-case application A/A as control.
The table separates changes against frontier (a34e53e08) from the
cumulative comparison with f8bc09b8f.

| Workload | Frontier steps → integrated | Earlier steps → integrated | Earlier gas → integrated |
|---|---:|---:|---:|
| 87 original application cases | 168,386 → 168,211 | 178,357 → 168,211 | 66,304,084 → 64,989,194 |
| 59 additional examples | 59,116 → 59,116 | 82,832 → 59,116 | 9,270,610 → 6,463,870 |
| Increment per ERC20 transfer | 308 → 308 | 350 → 308 | 256,360 → 243,620 |

The first two rows sum over inputs, without weighting by user demand.
Five original application cases save steps marginally and 36
cumulatively. Two of the additional examples have higher cumulative
steps, gas and checks. Across the 29 existing suites (12,030 cases)
the latest integration lowers steps in six and gas in seven. On the
three comparison and correlation suites (4,987 cases) it lowers steps
in 1,995 and gas in 2,197. None of the tracked resources increased
against frontier. The 145 earlier step regressions outside the
application suite against the pre-frontier release remain visible in
review.py. On the separate core suite, 13 of 738 improve in steps,
checks and gas with no measured increase. Seven existing class sizes,
signature verification and ERC20 transfer scaling match frontier.
The earlier and current compiler produce different hashes on ERC20
and both signature classes. ABI and selectors are retained.

The independently checked span tests and dynamic split tests use
their own A/A and two ABBA trials. All 159 and 157 respectively
match the final counters of the isolated builds. Steps decrease
on 149 and 116 cases. No recorded resource increases. A large
preview with two local LibraryCall operations falls from 90,846 to
75,486 steps, 8,493 to 6,189 checks and 10,145,330 to 8,181,810 gas.
The exact batch through the local gateway falls from 87,509 to
84,949 steps and retains the single LibraryCall. No inference about
network fees, production workload mix or proving time follows.

The editor matched all 144 fresh edit states across releases. Fresh
and reused diagnostics agreed on 120 states including 78 failures.
Median warm edits were 81.827 → 82.578 ms (8/12 paired wins) against
frontier. Scarb compares to f8bc09b8f, with eight ABBA cycles. Median
one-thread fresh builds were 1,292 → 1,402 ms and edits 322 → 305 ms.
Four-thread fresh builds were 734 → 684 ms and edits 314 → 292 ms.
The shared machine was busy. These measurements show parity of
repeated artifacts per release and inconclusive latency effects.

## Checks

The scoped lint, format check, 612 library tests in 11 crates and
112 example and end-to-end tests passed. Run from the challenge root
to validate the archived outputs.

```sh
for script in review staking spans editor consumer
do
  python3 rounds/meridian/$script.py
done
```

For fresh comparisons use the clean compiler trees workspace/frontier
and workspace/meridian with locked release cairo-test, cairo-compile
and sierra-compile. Each suite enumerated by review.py accepts
NEW.json --baseline frontier --candidate meridian, adding
--application for language/examples.py. Run twice. The release driver
links are created by link.py NEW.json and staking.py --build in a fresh
workspace. The flow class, scaling, signature and runtime_staking
drivers use --candidate meridian with the pinned earlier release.
The spans.py modes spanproof and dynamic capture both integrated
sides. editor.py takes a fresh output directory and consumer.py a new
JSON path. Preserve the original receipts for cross-release checks.
The component proofs cover selected arithmetic and execution
relations. The combined build remains subject to integration testing.
