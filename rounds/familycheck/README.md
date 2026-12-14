# Separate constant-array reconstruction from runtime loop costs

Before runtime measurement. The loopfamily Cairo test showed an
unusually large improvement on a constant array. The profiler for
test_debit_226 identified repeated array appends. Isolate the cause
with a separate profile, then supply the same records as public method
inputs in a fresh runner. Verify the same six functions including
exact errors, observed prefixes and mixed-origin and nested controls.
Inspect both numeric and named Sierra and retain the VM counters.
Include longer inputs not encoded in the Cairo test source.

## Results

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread,
7c6cc792a → 7f05bb25b. ABBA execution on one shared VM.
All 255 public calls agree, including 121 exact panic packets.
The module shrinks from 1,965 to 1,836 assembled words. Of these
calls 215 use fewer steps, six use up to five more. Gas falls
for 215 and increases by up to 710 for eight. Holes increase for
17, by at most three. Three calls incur up to three extra checks.

| Runtime inputs | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Bill, 256 rows | 14,629 → 10,044 | 2,048 → 776 | 1,606,160 → 1,058,620 |
| Bill, 4,096 rows | 233,509 → 159,804 | 32,768 → 12,296 | 25,644,560 → 16,841,020 |
| Debit, 256 rows | 11,184 → 9,648 | 1,540 → 1,156 | 1,226,100 → 1,045,620 |
| Debit, 4,096 rows | 178,224 → 153,648 | 24,580 → 18,436 | 19,542,900 → 16,655,220 |

With a literal array, the same 256-row debit uses 205,200 → 8,236
steps. The step weights attributed to array_append fall from
97,792 to 256 and store_temp from 100,877 to 2,969. The former
compiler repeatedly rebuilt a specialized array in the loop.
The changed cursor prevents specialization on the invariant table.
The much smaller runtime-input improvement is the appropriate
comparison for records supplied by a caller.

Run `python3 rounds/familycheck/runtime.py` to check the captured
programs, outcomes and counters and `python3 rounds/familycheck/profile_calls.py`
to compare the isolated constant profile to the full fixture.
For a fresh execution of the retained programs pass live to runtime.py.
Pass capture in a fresh output tree to regenerate results from release
trees workspace/rangecursor and workspace/loopfamily at the pins
in runtime.py. profile_calls.py writes the corresponding profile in
loopfamily, using the identical test and functions in isolation.
