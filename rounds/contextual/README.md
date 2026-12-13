# Composed call-site, tail, signed loop and restricted decoder passes

Before measurement. Test 24b7d3c6c against c06331688. The question is
whether demand-based private argument layouts preserve savings with
the new signed loop and tail optimizations and restricted scalar
decode. Require the real Starknet gas observation and exact panic
data. Include repeated ABBA on all four affected families and the
application controls. Measure trade-offs for short and mixed cases.
Preserve inactive masks and original entry points. Verify the compiler
gates across crates. Check actual deployed artifacts separately.

## Composed result

All counters at both endpoints for the four focused suites match those
of the isolated comparisons. Each pair of ABBA sequences reproduced
exactly on Apple M4 Max. The 104 decode cases had 90 step improvements,
262 signed call cases had 204, 352 tail cases had 244 and 119 signed
loop cases had 64. The ten short loop increases remain, up to five
steps, two checks and 640 gas. Nine tail and 66 call cases have more
holes. Eight of 287 earlier product tests also benefit from the tail
change. All 146 application cases, 221 wide, 101 indexed and 738 active
core tests are unchanged from c06331688. Suites overlap in behavior and
are not a weighted estimate of ordinary programs.

Run python3 rounds/contextual/review.py to regenerate source digests
and compare every retained metric. To regenerate each suite, build
locked release cairo-test in workspace/spectrum and workspace/contextual,
then call each SUITES script twice with distinct output paths and
--baseline spectrum --candidate contextual. Add --application for the
app pair. Run rounds/flow/core.py once with those same revisions.
The combined compiler passed formatting, scoped Clippy and 594 release
tests across filesystem, semantic, compiler, lowering, Sierra generation
and assembly, Starknet, class and integration crates. Class-size
evidence in [signedparams](../signedparams/README.md) is isolated to
that change.
