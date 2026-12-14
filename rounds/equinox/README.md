# Integrated compiler checks for arithmetic, loops and typed data

Before measurement. Compare zenith at 077c9d25b against one combined
release after the test-only productcheck correction. Prioritize
independent loop origins, eliminating repeated construction of
literal aggregates, weighted and full-width settlement calculations,
bounds-preserving u128 balance schedules, cursor and field decoding,
and observable failure order. Omit the experimental statement motion
cache (lastedge) because whole-project timing was mixed. Hold the
fullratio candidate unless paired with a validated correction for
the small widened-product regression. Record the final list of
applied patches before the first measurements.

Repeat the fixed application, core, arithmetic, compiler, diagnostics,
class, ABI-dispatch, Scarb and staking checks, recording regressing
metrics. Match common endpoints exactly on the shared zenith revision.
Use independent expectations for dynamic inputs and retain earlier
results where the isolated passes and integrated result differ.
Measure whole-project effects separately from a local kernel, and
execution and gas separately from build times and allocated bytes.
Expect no changes to the installed VM, protocol, gas tables or judge.

## Frozen build

Compiler c8dca1b63e233152403504109340fd9989e9f4c2 follows
077c9d25b through test-only 9e3ad2090 and table forwarding
56f4b467c. Integrated the following in order.

* Loop origins 7f05bb25b, full debits 97b23ccf0 and whole-region
  coefficients d1e8c021d. Two independent additions to test.rs
  were concatenated after verifying their exact common prefix.
* Slices ad4be781e, residual cursors a618defee, redundant pop
  guards 0032aa180, casts 887a6b9a7 and interleaved casts e7cdd95e7.
* Inline ratios 1e9337250, full ratios 7c54ebf09 and caller widths
  and fixed scales 327cadb77. The last patch restores the efficient
  narrow schedule for the small widened-pair regression.

The independent bulk override and statement cache experiments are
excluded. A further derived-schema experiment changed a direct
get_available_gas observation and is also excluded. These comparisons
exercise ordinary values and effects with sufficient gas. Observations
of exact remaining gas and outcomes under a binding gas budget can
change when execution charges change, including on integrated passes.
No theorem here claims equivalence for those observations.
