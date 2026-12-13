# Retain signed ranges through non-inlined function arguments

Before measuring. A developer factoring a checked calculation into a
helper should still get the same cheap arithmetic when all of that
helper's inputs originate in narrower scalar types. Reuse the existing
private typed specialization scheme. Keep signed and unsigned paths
disjoint, including if a value is also converted to felt. Require
copyability, inclusion, and a strict decrease in one or both bounds.
Disable on any target without upcast. No change to entry points,
parameter order, return layout, panic handling or the execution of
effectful function bodies.

Check direct and nested arguments, struct fields, mixed signs,
wrappers using wide products, aliasing and independent wide calls,
first and second overflow, and an observable log. Compare against
c06331688. Watch for variant explosion, compile cost and impacts on
earlier signed products and loops. Verify core, application, Lean
and emitted artifacts before acceptance.

## First result and second hypothesis

The first pilot on 327 cases had exactly zero changes. Those helpers
were explicitly marked inline(never), which disables specialization.
Removing that directive also produced no gains on those small examples,
because the standard inliner already exposes those products. Keep
the explicitly excluded cases as controls. Before expanded measurement
add larger naturally retained calls and recursive edges. A two-case
smoke test suggests substantial reductions when a helper is large
enough to remain separate. Include a struct, tuple, mutation and
a wide argument where not every operation can be proven safe.

## Code-size hypothesis

A compiler test which made both the wide helper and its consumer root
functions produced 727 vs 599 Sierra statements, so the original
assertion of universal shrinkage failed. Retain that adverse result.
Use the regression test to verify both roots' parameter requirements.
Independently measure normalized exported programs and emitted words,
including narrow-only variants where the wide helper lives in a nested
module, direct root helpers, and a second wide caller. Check the
compiler policy switch and the unchanged inline(never) case.

## Result

Compiler 5de351274 versus c06331688. Apple M4 Max with one Rayon thread,
two full A B B A comparisons. In 262 tests of retained helpers, 212 gas
estimates and 204 step and range-check counts fell. None rose. 66 cases
acquired one memory hole. The 327 forced cases, previous signed and wide
suites, 146 application controls and the core tests remained stable.
The 256-row exposure calculation including assertions used 177,307 →
18,465 steps, 37,888 → 1,792 range checks, 34,967 → 1 holes and
24,008,720 → 1,971,840 estimated gas. This test exercises repeated
specialized calls. Its speedup cannot be applied to already inlined code.

### Deployment trade-off

Nine compiled contract classes kept their ABI and entry point selectors.
For i128 the narrow-only contract fell from 1,260 to 325 CASM words.
Wide-only stayed at 1,248. With both methods reachable the class grew
from 1,532 to 1,536 and its Sierra program grew from 657 to 737 words.
The plain all-roots compiler retains the original too, growing from
954 to 976 CASM words. Real --optimize-class-size invocations selected
the smaller narrow-only class at all three widths, and the original for
all mixed and wide cases. --max-casm-words accepted 325 and failed
closed at 324 on the narrow i128 contract. These are compile-time
measurements. There was no live deployment.

### Replay

Run python3 rounds/signedparams/review.py to check both ABBA samples,
the negative control, Lean argument transport lemmas, assembled programs,
classes and CLI policy. The model assumes each argument witness has
the declared type. For fresh captures, build locked release cairo-test,
cairo-compile and sierra-compile in workspace/spectrum and
workspace/signedparams at the two pinned commits. Pass a fresh JSON
path and --baseline spectrum --candidate signedparams to the scripts
in review.py, twice per pair. Add --application for language/examples.py.
Repeat regions.py with spectrum on both sides and run rounds/flow/core.py
once on the pair. Run images.py with the full candidate commit then an
output path. Create matching detached trees suffixed image, build
starknet-compile there and use rounds/flow/link.py with each tree,
workspace/<name>-classes and classes.rs. Run contracts.py with a fresh
contracts.json and compact.py with compact.json in the same directory.
