# Whole-release comparison to the frozen upstream compiler

Before measurement. Previous cumulative comparisons begin at the
early fork f8bc09b8f. Run unmodified user sources on the pinned
upstream release 5972a12ede7ef3e197da187f10c5ff20ca47278b and
the complete integrated release. Use each compiler with its own
library, so results include compiler and corelib changes. The two
contract projects are identical. Include the 87 upstream tests,
59 ordinary Cairo examples, the original ERC20 dispatcher, seven
contract classes, both complete Jezero account suites and all three
pinned staking entry points on a simulated ledger. Compare authored
arithmetic and table cases separately. Reject changed ABIs, selectors,
unexpected class compatibility, failure order, source digests or
counters that differ from the integrated measurements on the common
arm. Preserve direct observations, unfavorable results and coverage
gaps. This is a pinned comparison against the ancestor of the fork.
It does not measure the current upstream main branch.

Check session edits, malformed documents and CPU timing separately.
The user-facing timing study in bulkrefresh controls library version
explicitly. No estimate of end-to-end proving speed is implied.

## Results against the original ancestor

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1, RAYON_NUM_THREADS=1,
two ABBA runs of the fixed suites reproduced the same counters.
All seven contract classes retained their ABI and selectors with
no compatibility error. ERC20 and the two account class hashes
changed. No deployed state, live fees or proof times were measured.

| Operation or suite | VM steps | Range checks | Gas | Holes |
|---|---:|---:|---:|---:|
| 87 upstream contract tests | 178419 → 168211 | 13714 → 13411 | 66311544 → 64989194 | 9741 → 8435 |
| 59 authored Cairo examples | 83104 → 59116 | 11201 → 6908 | 9300210 → 6463870 | 1943 → 477 |
| One more ERC20 transfer | 350 → 308 | 27 → 21 | 256360 → 243620 | 71 → 69 |
| 256 balance reads including setup | 42872 → 39557 | 3600 → 3600 | 29224490 → 28885340 | 10282 → 9517 |
| Mixed 64-staker query | 93869 → 84905 | 9374 → 6942 | 41993190 → 40848260 | 17657 → 19193 |
| 256-position pool query | 194109 → 184836 | 23989 → 21673 | 86320620 → 85468680 | 11752 → 13032 |
| SHRiNCS SHA-256 validation | 3125359 → 1484055 | 506513 → 188439 | 4340622515 → 4105057089 | 207924 → 24245 |
| SHRiNCS BLAKE2s validation | 462057 → 364628 | 82814 → 55999 | 61744950 → 49637760 | 16443 → 14018 |

Each suite total counts each test once. The 36 cheaper upstream
tests and 51 unchanged tests have no step regressions. Of the 59
examples, 32 use fewer steps, 25 stay level and two empty workloads
get costlier. batch_transfer_0 rises from 54 to 60 steps and
records_0 from 39 to 40. Transfer slopes retain four reads, four
writes and one event per additional call. The read series has a
distinct first iteration. Both staking series use local storage
fixtures with checked oracle results. Several account codec tests
use more holes. Treat these as execution resources on this corpus.
Contracts reading remaining gas or branching on reserve success may
return different results. Keep a reference artifact for those callers.

The generated balance, literal table and sibling-loop suites cover
405, 120 and 231 tests separately. Steps fall on 199, 46 and 193
tests respectively, and rise on 53, 2 and 10. Some repeated literal
tables and loops improve by over 20 times, with no implication for
the typical application. The most dramatic isolated before/after
ratios can be higher when a previous optimization introduced the
bottleneck. Use the direct figures here for cumulative claims.

## Review

Run `python3 rounds/stock/review.py` from the challenge root. It
checks both endpoints and their caller source bindings, A/A controls,
independent captures, class compatibility, entry-point behavior and
the common endpoint against the integrated experiment. For fresh
captures in a separate checkout use workspace/base at 5972a12ed and
workspace/equinox at c8dca1b63, with locked release cairo-compile,
sierra-compile and cairo-test plus the local pinned projects documented
in flow and regions. Build both link.py drivers with their own new
link.json paths. Run the four SUITES generators in review.py and
flow/signature.py with fresh paths and --baseline base --candidate
equinox, adding --application only for examples. Use base on both
arms for the examples and signature controls. Run run.py classes
and run.py scaling with new output files. Repeat once. Capture the
three storage harnesses with contracts.py NAME --capture. The direct
gate uses the equinox receipts to check the common candidate.
