# Signed product in tail position

Independent checking of the prior branch found that a direct return
of a bounded i128 multiplication retains the entire multiplier. The
optimizer had only recognized the match and destructure case. Before
measuring this change, require the exact core callee and preserve its
PanicResult::Ok((value,)) ABI if it is returned directly. Do not
alter any return arguments, re-evaluate operands, remove effects or
rewrite a feasible overflow. Keep the original on any unrecognized
layout. Compare both naked and wrapped cases, zero, negative
coefficients, both sign extremes, mixed i64/u64 and wide overflow
controls. Compare to c06331688, the combined compiler retaining
the unhandled direct tail. Inspect call overhead and program sizes.

## Result

Compiler d0e29dc13 against c06331688 on Apple M4 Max. Two interleaved
A B B A runs and an unchanged A A control. In 352 tests, 253 gas
estimates, 244 step counts and 235 range-check counts fell. None of
those metrics rose. Nine cases have more memory holes, up to 11 → 45
in a narrow wrapper. This warrants a separate resource policy.

| Test including assertions | Steps | Estimated gas | Range checks | Holes |
|---|---:|---:|---:|---:|
| series_256 | 20,273 → 7,205 | 2,586,640 → 756,240 | 3,584 → 512 | 3,032 → 1 |

The previous product suite found eight additional direct returns with
lower costs. All 221 wide, 318 signed, 185 join and 146 application
controls and the core run held steady. An earlier application run had
the wrong candidate and was excluded. Both verified-app receipts
pin the intended revision.

Run python3 rounds/signedtail/review.py to check the recorded digests,
counters and the Lean theorem about the success envelope. The independent
[bytecode checks](../wideproductcheck/README.md) cover 20 eligible
functions and 39 retained controls. These checks do not establish the
correctness of arbitrary Rust lowering. To regenerate, build the locked
release tools in workspace/spectrum and workspace/signedtail, run each
fixture script named in review.py twice with a fresh output path and
--baseline spectrum --candidate signedtail, adding --application for
language/examples.py. Use spectrum for both arms of the control and
rounds/flow/core.py once with the original pair.
