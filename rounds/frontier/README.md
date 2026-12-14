# Test code generation and compiler scalability together

Before measurement. Compare to c3f906e732490ca24d428932a6f84f23cef27417
(confluence). Bring together the repaired arithmetic reuse pass, mixed
update scheduling, subtotal normalization, the array fact arena, the
pending inline queue and the resident runner. Expect unchanged calls,
storage, panic behavior and ABI. Arithmetic changes may alter class
hashes and affect real costs even on existing workloads. An identical
VM artifact must still give identical execution and profiling. Inspect
stale fixtures independently and keep repairs separate.

Use A/A, repeated ABBA with exact source/binary identities, host
oracles and panic cases. Compare emitted resources on arithmetic,
control flow, strings, arrays, serialization, contracts, corelib and
Starknet, including the known adverse first-fault and tuple cases.
Check end-to-end examples, Scarb consumer builds, memory on large
inputs and repeated calls. Report setup cost separately. Keep the
historical control separate from the marginal effect of integration.
Require release tests, formatting, scoped Clippy and a reviewable
list of differences. Network fees, production use and proving time
are outside this evaluation.

## Execution and size

Apple M4 Max on macOS 15.3.1, Rust 1.97.1 and one Rayon thread for
the compiler command line. Candidate a34e53e08846f0c69c2657983905ac0af464baf0.
Use the preceding integrated release c3f906e73 for marginal comparisons.
Two ABBA runs agreed over all 29 suites. On the 27 previously covered
suites (9,320 cases), 1,162 used less estimated gas, 1,160 executed
fewer steps and four had fewer holes. No measured counter increased.
This includes 146 application controls that did not change at all.

The other two suites (2,710 cases) exercise update scheduling.
1,836 gas estimates fell, 1,565 paths took fewer steps and 1,490 needed
fewer range checks. **145 paths executed more steps.** The worst mixed
case cost five extra steps, and the worst price case cost two.
No measured gas estimate increased here. All test inputs and expected
panic payloads are retained in the source generators.

| Generated workload | Steps | Range checks | Estimated gas |
|---|---|---|---|
| 256 mixed bills | 11,819 → 7,211 | 2,049 → 513 | 1,325,230 → 756,910 |
| 256 metered items | 24,106 → 14,634 | 3,841 → 769 | 3,293,770 → 2,029,130 |

Use the earlier f8bc09b8f for the following **cumulative** comparisons.
All 87 original Starknet tests passed. 31 improved in steps and estimated
gas. The suite total fell from 178,357 to 168,386 steps and 66,304,084
to 65,019,854 estimated gas. Of the other 59 language examples, 32
improved and two regressed. Their combined step count went from
82,832 to 59,116. These are unweighted suite sums.

The marginal cost per ERC20 transfer fell from 350 to 308 steps and
from 27 to 21 range checks. The two SHRiNCS validation paths showed
different savings. SHA-256 fell from 3,125,359 to 1,493,179 steps
and 506,513 to 192,912 range checks. The 4,524 block calls are
unchanged, so estimated gas fell only from 4,340,622,515 to
4,106,228,189. BLAKE2s fell from 462,057 to 373,768 steps and
61,744,950 to 50,810,970 estimated gas. Some signature cases
had more memory holes than c3f906e73. The staking build emitted
84,392 Sierra statements instead of 84,889, with one more function.
These measurements do not time a prover.

## Editor and Scarb

Compared with c3f906e73, all 144 fresh editor outputs matched and
the incremental runs matched their fresh builds. The 120 diagnostic
states include 78 invalid edits. Warm edits went from 95.025 to
95.986 ms (4 wins in 12 cycles), cold starts from 2458.827 to
2416.756 ms. An identical-code control moved from 88.823 to 120.300
ms for warm edits. The host was shared with other builds.

Across eight ABBA cycles of Scarb against f8bc09b8f, one-thread fresh
builds went from 930.03 to 898.76 ms and edits from 259.95 to 272.51 ms.
Four-thread fresh builds went from 629.10 to 610.10 ms and edits from
278.59 to 285.22 ms. Artifacts were stable within each revision. These
measurements do not establish a reliable wall-clock improvement.

Three of 738 active corelib tests used fewer steps. The remaining
counters matched, with the original three print tests skipped.
The byte span position and equality tests saved one and two steps
respectively. The iterator product test saved one.

## Check the receipts

Run each command from the challenge root with Python 3.14.

```sh
python3 rounds/frontier/review.py
python3 rounds/frontier/dispatch.py
python3 rounds/frontier/staking.py
python3 rounds/frontier/editor.py
python3 rounds/frontier/consumer.py
python3 rounds/frontier/snapshots/review.py
```

For fresh runs, build locked release cairo-test, cairo-compile and
sierra-compile in workspace/confluence and workspace/frontier. Use the
generators named by prior and extra in review.py with a fresh output
path, `--baseline confluence --candidate frontier`, and `--application`
on language/examples.py. Repeat twice. Use flow/core.py for the core
tests. Follow the class and scaling instructions in [the preceding
round](../confluence) with frontier as the candidate and this directory's
link.py and staking.py. The scaling collector writes the measurements
before it flags a historical read-cost assumption. The boundary check
independently verifies the matching read syscall counts. Use new output
paths for consumer.py and editor.py. See [the runner study](../regions/resident)
for isolated setup costs and [the inline queue study](../persistent)
for memory results.
