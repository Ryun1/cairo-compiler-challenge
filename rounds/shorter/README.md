# Select an exact check for short and typed signed differences of unsigned amounts

Before measuring. Two- and three-charge widened u256 debits are still
200 and 100 gas above f8bc09b8f in the default composed release. For
an opening and charges that fit one limb, replace the full word proof
by a scalar borrow on a typed subtotal if its range is below 2^128.
If the charge total can exceed that range and there are at most three
charges, try preserving early failure using scalar checked subtraction
on each prefix. Compare the full chain with the field split for longer
inputs. Do not reinterpret the overflow payload or change the point
at which a fallible or stateful expression is evaluated.

Check all 420 converted cases against both the preceding and earlier
forks and include mixed arithmetic and failure controls, both low and
high field representatives, capability exclusions, and representative
application workloads. Retain negative results.

## Result and trade-off

Apple M4 Max, macOS 15.3.1, RAYON_NUM_THREADS=1. Compare 959ac5e48
to both f8bc09b8f and its direct parent 50cf47d0d, with an A/A
control for each and two identical ABBA captures. Against the earlier
fork, 408 of 420 estimated gas values fell and 12 were unchanged.
All 120 gas regressions previously identified in the commerce run
are gone. Of the same 420 tests 315 reduced steps but 84 increased
them, the worst early failure from 62 to 97. 75 cases have up to
three more memory holes and 38 need up to two more range checks.

Isolating this change against the direct parent, 270 of 420 cases
used less gas and the others were unchanged. 158 reduced steps, three
increased them. A three-charge case needs 30 steps vs 26 and three
range checks vs one. Among the 69 mixed tests, both converted controls
recover 100 gas to reach 9,620 and 4,010 respectively. The success
path pays four extra steps and two additional range checks. The
146 application and 738 core controls have identical counters.

Run `python3 rounds/shorter/review.py`. Recapture using the
converted/fixtures.py and regions/debits/fixtures.py drivers with
a fresh output path, `--baseline previous` or `--baseline signed`
and `--candidate shorter`. Use the same baseline for both arms for
the control. Compare to signed with language/examples.py --application
and flow/core.py. 124 scoped Rust tests, Clippy and formatting passed.
Lean checks both the subtotal and the early-exit strategy for arbitrary
admissible scalar witnesses. This relies on the compiler checking input
types, evaluation order, failure payload and lack of effects in a region.
