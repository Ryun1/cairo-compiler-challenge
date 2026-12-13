# Checked arithmetic and representation selection

Baseline is perf/budget 0068638b66b764fbbace91b2090c4d75f74df4ce. The experiment
changes cairo-lang-lowering only. The existing judge and corelib stay fixed.
Before running the candidate, the hypothesis is that recovering narrow SSA
witnesses and singleton literals for checked unsigned addition and subtraction
can eliminate overflow paths, range checks and subsequent narrowing checks.
Use existing bounded Sierra operations only. Keep the success arm's type and
all effects. Reject a proposal unless interval inclusion, exact endpoints,
operation identity and target eligibility all check. Checked arithmetic that
can overflow must retain both arms. In particular, a variable with a narrow
test value and a wide legal type is not evidence of a narrower range.

Measure VM steps, gas estimates, range checks, holes and other counters on
idiomatic widening, arithmetic chains, subtraction, downcasts, mixed div/rem,
and negative controls including overflow. Compare real corelib, Starknet and
Jezero SHRiNCS tests. Retain regressions. Check selected CASM against the
arithmetic model with independent Lean proofs. Use ABBA and repeat. No network,
whole-compiler verification, proving time or global optimality claims.

## Product fusion experiment

Add a candidate for unsigned wide multiplication followed by a checked downcast.
The two input intervals must establish both exact product endpoints and prove
the downcast total. Retain the original wide value for other consumers. Keep
the typed product for the next arithmetic operation. Do not materialize a
bounded product where the downcast still has a failure path. Test byte packing,
maximum products, partial casts, nonconstant inputs and earlier controls. Compare
with 0068638b6 on the same host and compare overlapping cases with b8927d6d0.
A successful rewrite should remove at least one range check. Assess spill
costs, generated code, real workload effects and failure cases separately.
