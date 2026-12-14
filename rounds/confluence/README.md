# Interactions between numeric proofs, data movement and compilation

Before measurement. Compare the integrated compiler to af2058f56
on a fixed set of consumer boundaries. Keep the f8bc09b8f starting
point as a separate cumulative control. Combine arithmetic prefix
fusion and branch reasoning, typed call specialization, checked
conversions, temporary arrays, projected forwarding, equality joins,
exact CASM size calculation and managed snapshots. Exclude dead
arithmetic reuse until the negative direct-return results are addressed.
Treat any machine cost change from the compiler-only projects as a
bug until investigated.

Check clean release builds, generated and ordinary applications,
corelib and end-to-end tests, complete class ABIs, sizes, signatures,
ERC20 marginal costs, staking, editor updates, diagnostics and Scarb
builds. Record reviewable counter examples, including slowdowns,
increased resource usage, timing noise, changed compilation output
and startup costs. Keep the versioned source pins and class artifacts
distinct. Rebuild drivers from Cargo's matching dependency graph.
Use one Rayon worker, repeated ABBA and independent replay. Execution
and compilation are separate outcomes. No claim about actual proving
time, network fees or production readiness.

## Outcome

Pinned c3f906e732490ca24d428932a6f84f23cef27417, Apple M4 Max,
macOS 15.3.1, rustc 1.97.1, Lean 4.36. One Rayon worker except
where specified. Scoped Clippy and 612 release tests passed, including
112 example and end-to-end cases. Two ABBA captures of each of 27
suites agreed. Against af2058f56, 1,689 of 9,320 cases used less
estimated gas, 1,142 fewer steps and 619 fewer range checks. None
increased any of those three measures. 84 gained memory holes.
Eleven of 738 active core tests improved gas and steps, with three
other tests skipped by corelib. The three new suites reproduced the
individual order, envelope and helper results exactly. The migration
and temporary-array replays also reproduced their individual VM
counters.

| Boundary | Reference | Steps | Range checks |
|---|---|---|---|
| Existing 87 Starknet tests | af2058f56 | 168,576 → 168,386 | 13,443 → 13,443 |
| Same tests, cumulative | f8bc09b8f | 178,357 → 168,386 | 13,714 → 13,443 |
| 59 generated language examples | f8bc09b8f | 82,832 → 59,116 | 11,201 → 6,908 |
| Migration via local dispatch, 256 entries | af2058f56 | 31,807 → 27,952 | 4,128 → 2,843 |
| Marginal ERC20 transfer | f8bc09b8f | 350 → 308 | 27 → 21 |
| SHA-256 account validation | f8bc09b8f | 3,125,359 → 1,493,216 | 506,513 → 192,912 |

The cumulative results include earlier work. For the 24 suites
available at f8bc09b8f, 5,234 of 6,151 had lower gas estimates and
four higher. Steps increased for 144 and range checks for 42.
Two generated language examples cost more. Of the actual 87 Starknet
tests, 31 got cheaper and none grew. The summed gas estimate fell
from 66,304,084 to 65,019,854. The SHA validation still made 4,524
hash calls. Gas fell only from 4,340,622,515 to 4,106,231,889.
Staking had one more function and 84,889 → 84,417 Sierra statements.
These measurements exclude network charges and actual proof time.

### Development workflow

For a persistent compiler client against af2058f56, first sample
medians were 1,843 → 1,928 ms. Warm edit medians were 150.84 → 69.51
ms through CASM, faster in all twelve paired cycles. Each cycle
alternates ABBA or BAAB and includes two fresh reference streams.
All 144 reference states agreed across versions. The A/A warm control
measured 155.40 and 151.63 ms. Peak RSS was 813.8 → 814.2 MB.
Diagnostics on the 120-state error and repair script matched, including
78 invalid states.

The offline Scarb consumer, compared separately to f8bc09b8f, had
one-thread median fresh builds of 882.89 → 865.13 ms and edits of
265.22 → 271.72 ms over eight ABBA cycles. Four-thread fresh builds
were 615.31 → 612.84 ms and edits 294.69 → 304.24 ms. Artifacts
within each arm were stable, with different hashes across versions.
These loaded-host observations do not establish a general Scarb
speedup.

### Reproduction

From the challenge root run the five scripts review.py, dispatch.py,
staking.py, editor.py and consumer.py in rounds/confluence with
Python assertions enabled. They validate the committed receipts,
pins, regenerated workloads, driver identities and counter continuity.
For new measurements use locked release builds at the stated revisions
in workspace/previous, workspace/certified and workspace/confluence.
Use new output paths and link the release images before collecting
classes and signatures. The generator lists in review.py use
`--baseline certified --candidate confluence` with `--application`
for language/examples.py. The flow class, signature, staking and
scaling drivers use previous as their reference. For paired editor
streams pass editor.py an unused directory, and for the Scarb rebuild
pass consumer.py a new JSON file. Keep original binary identities
separate from rebuilt artifacts.
