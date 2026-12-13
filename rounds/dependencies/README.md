# Narrowing the incremental dependencies of a class search

Baseline e22a1bb7456cc8a74e1e4ea9244b1e116e3b55a1. The first size selector
changes the whole optimization settings input between passes. This forces
unrelated lowering queries to validate or rerun. Hypothesis before measurement:
expose a separate Salsa input read only for eligible representations and reduce
wall time in the size-aware compiler. Preserve both candidate policies and
all selection, diagnostic and size checks. The main correctness risk is stale
results on switching between policies. Compare the switched output with
independent builds and test repeated changes in both directions. Run the same
15-class ABBA benchmark twice with an A/A control and retain all observations.

## Mechanism and validation

Candidate `dbac1baf76208a1f0be083f61570b9215d7bce1a` on perf/class-dependencies.
The extra input is consulted only for an eligible call after its specialized
body meets the existing profitability and recursion checks. Keep back edges
intact while estimating the variant. Do not invalidate the general optimizer
settings or the semantic inputs to compare the two alternatives. A static
configuration veto still takes precedence over this dynamic switch.

The new integration test compiles a contract with mixed callers, compares
both cold policies and switches a shared database through off, on, on, off,
off, on. Each result must match the corresponding complete fresh class. A
first draft checked diagnostics outside the project. Scoping diagnostics to
the actual input crates as in compile_path resolved the test harness failure.
The 329 release tests in lowering, Sierra generation, Starknet, tests and
starknet-compile passed. Formatting and Clippy passed.

The local export results/class-dependencies.mbox has SHA-256
`4580459f9034978f234b8d8f82ffa1d18090ebb6f23443d4660443095031af0f`.
Replaying on the baseline in a clean clone yielded the same tree
`22b9f67c1b829c1b6e336b70401159feb38c4363`. Reverting this commit restores
the broad invalidation policy.

## Replay

Follow [the size experiment](../targets/README.md) first. Keep the baseline
in workspace/targets and the candidate in workspace/policy. Use the two
review commands to check retained measurements and boundary outputs.
For new runs in a fresh directory, copy the experiment scripts and README
to another sibling of rounds/targets. Keep receipts out of its initial tree.
The driver and CLI builds are linked with the same compiler dependencies.

```sh
python3 rounds/dependencies/measure.py review
python3 rounds/dependencies/cli.py review

set -eu
out=$(mktemp -d rounds/fresh.XXXXXX)
cp rounds/dependencies/*.py "$out/"
python3 "$out/measure.py" build
for pass in control one two review; do
    python3 "$out/measure.py" "$pass"
done
python3 "$out/cli.py" "$out/limits.json"
python3 "$out/cli.py" review
```

For the separate final comparison with the same compiler in single-pass mode,
record one control and two independent comparisons. Use the same output
directory as above, or just run the final review on the retained directory.

```sh
python3 "$out/overhead.py" "$out/plain.json" --control
for pass in first second; do
    python3 "$out/overhead.py" "$out/$pass.json"
done
python3 "$out/overhead.py" review
```

## Effect of narrowing the dependency

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, one Rayon thread.
Both revisions used the size search. Each column is a median of four
measurements from two ABBA comparisons. All four opposing pairs below
exceeded the larger of 3% or the full relative spread of the A/A control.
The total is the sum of 15 sequential per-class measurements in each arm.
The timing boundary is identical to [the size experiment](../targets/README.md).

| Class | Broad switch, ms | Narrow switch, ms | Reduction | Control spread |
|---|---:|---:|---:|---:|
| All 15 | 4,029.10 | 3,355.32 | 16.7% | 9.1% |
| SHRiNCS SHA-256 | 1,068.97 | 757.39 | 29.1% | 11.0% |
| SHRiNCS BLAKE2s | 932.95 | 700.15 | 25.0% | 10.1% |
| ERC20 | 267.94 | 235.26 | 12.2% | 6.7% |
| Storage maps | 201.84 | 180.60 | 10.5% | 5.4% |

Individual results for the remaining eleven workloads did not consistently
clear that threshold. Every emitted Sierra program digest, compiled class
hash, ABI digest, selector list and size matched the initial size-aware
compiler. The 14 CLI cases retained identical output or rejection, including
the two mixed functions which need different choices for different budgets.
This comparison concerns compiler latency for an opt-in mode. It does not
establish execution savings, incremental editing speed or a Scarb build time.

## Final cost of the optional mode

A separate same-revision comparison of default builds and size-aware builds
on dbac1baf7 gave medians of 3,055.06 ms and 3,389.92 ms respectively across
the same 15 classes. The observed 11.0% increase is smaller than the 13.0%
control spread, so its magnitude is uncertain. Two individual increases
cleared the threshold on all four pairs. SHA-256 went from 675.06 to 757.15 ms
(+12.2%), and storage maps went from 171.06 to 185.43 ms (+8.4%). This mode
is intended for artifact selection under deployment constraints. Ordinary
builds retain single-pass compilation. Do not combine timing ratios across
different experiments.
