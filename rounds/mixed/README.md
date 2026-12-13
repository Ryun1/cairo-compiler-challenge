# Mixed arithmetic regions

Before measurement, target the gap between scalar random expressions
and complete applications. Vary graph shape, overflow order, constants,
typed inputs and early exits together. Generate fresh signed, u256,
checkout and array computations. Compare against Python mathematical
integers with a check at each source operation, including subtraction
underflow, explicit panic, division failure and stopping before invalid
data. Run f8bc09b8f versus the default integrated compiler 31eece534
with one A/A seed, then 256 seeded ABBA groups of 64. Retain the
sources by generator digest, panic counts and all adverse counters.

## Results

All 16,384 tests completed on all four runs of their seed. Of these,
7,441 checked the exact panic payload. The A/A control gave identical
counters. 5,538 successful tests and 5,114 panics reduced steps. All
566 step increases were panic paths. Gas fell in 11,224 tests with no
increases. Range checks rose on 750 panics by at most four, steps by at
most 36, and holes by one on two panics. No successful test had a higher
counter. The largest step regression (seed 73330, case 48) was 72 → 108.
The sample intentionally overrepresents boundary values. Test counts
are evidence of coverage and do not predict the frequency of savings
in user programs. These are runner estimates. No network or proving
time was measured.

Run `python3 rounds/mixed/review.py`. To regenerate, use
measure_mixed.py with control then check, each followed by a fresh
output directory. The script reuses the independent differential
runner with the mixed generator and refuses a changed source or
binary on resume. See check/manifest.json for build and host details.
