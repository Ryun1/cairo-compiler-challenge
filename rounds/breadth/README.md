# Integrate general arithmetic, typed calls, loop and byte changes

Before measuring. Compare bd1ebd09c against c06331688. The candidate
adds 24b7d3c6c, 0c9651fc5, 3bbc7bd24, 15db27287, 560b62724 and
5548d5c04. Distinguish byte library code from compiler optimizations.
Require application tests including gas-sensitive validation, active
core tests, previous typed return, parameter and arithmetic families,
loop controls, mutable and early exit cases, byte boundaries and
scalar decoding. Record memory holes separately. Look for interactions
between loop specialization and byte iteration. Keep class size and
execution cost separate. Use repeated release ABBA from the existing
challenge. Inspect any failures or unusual counter increases.

## Combined measurements

Two identical release ABBA sequences on Apple M4 Max, one Rayon thread.
All 15 families reproduced case by case. The 59 ordinary cases changed
from 66,843 to 59,116 steps, 7,412,530 to 6,463,870 estimated gas,
7,948 to 6,908 range checks and 1,290 to 477 holes. Four byte cases
drive this change. Of 87 original Starknet tests only the Keccak byte
case changed. This adds 129 steps and nine checks, saves 45 holes and
lowers estimated gas by 10,470. The 738 active core tests include
13 reduced gas and step counts and two hole increases.

In the 70 simultaneous-total cases, 55 gas estimates fell and eight
rose. In 119 single signed totals, 75 fell and nine rose. In 226 byte
inputs, 214 gas estimates fell and one rose. The full typed argument,
return and signed cancellation counters agree with the relation branch
for the common candidate. Workloads overlap. Summed counts should
not be used to predict a random Cairo application's costs.

The combined compiler initially failed one golden test. Replacing only
corelib/src/byte_array.cairo by its parent file reproduced the previous
libfuncs_coverage fixture. The new coverage contract retains all selectors,
its ABI, and the same 236 generic libfunc families. Its Sierra program
grows from 8,715 to 9,148 words, its CASM from 22,883 to 23,522. A
fixture-only child aa638b04d refreshes the Sierra, class, assembly,
compiled and legacy hashes. After regeneration 597/597 release tests
passed across the nine scoped packages with regeneration off.

Run python3 rounds/breadth/review.py to recheck receipts. For fresh
measurements build locked release cairo-test at the two pinned commits
in workspace/spectrum and workspace/breadth. Run each SUITES script
twice with fresh output paths and --baseline spectrum --candidate
breadth, adding --application for language/examples.py, then run
rounds/flow/core.py once on the same pair. The isolated library
and lowering results are in bytechunks, bytestream and
regions/multitotal. These VM observations do not measure a prover.
