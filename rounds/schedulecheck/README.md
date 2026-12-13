# An executable checker for mixed update proposals

Before measurement. Independently evaluate the pure scheduling function
of e1f000cd8, including the one-check versus many-check decision.
Connect accepted proposals to the source prefix, typed interval, fault
direction and original-handler theorems. Exercise updates chosen across
a 32-instruction window using exhaustive short programs and deterministic
long programs with endpoints near host overflow. Prove an independent
acceptance function sufficient on every represented input. Run it over
the actual Rust proposals and adversarial inputs that lose the first
prefix, the last suffix or the representable upper bound.

A planner failure or approximation must leave a valid source unchanged.
Use checked structure and source-derived types, a clean build, bounded
replay and explicit counts. This target is the numeric part of translation
validation. Matching SSA identities, error handlers, dominance, effect
purity and legal Sierra lowering remain compiler responsibilities. The
separate instruction-level check addresses some of those interfaces.

## Result and replay

Run `python3 rounds/schedulecheck/check.py --tree workspace/candidate`.
Any local Cairo repository with the pinned object works. The replay
extracts the original schedule.rs, the original operand and target
types and the Sierra target constant by Git object. The driver compiles
these with Rust overflow checks, then feeds returned segments into
the independently executable Lean checker. Capture and clean replay
used Rust 1.97.1, Lean 4.36.0 and Python 3.14.6 on Apple M4 Max.

The 46,656 six-step programs and 32,768 longer or boundary probes
gave 35,284 schedules with 75,862 selected segments. The harness
checks ordered non-overlap, window limits, first and last operators
and strict check-count improvement over the same-direction run count.
All 30,286 unique normalized certificates were accepted and all
49,631 negative cases rejected. The latter include synthetic examples,
malformed bounds and invalid caps. They test rejection rather than
estimating robustness against arbitrary compiler faults.

Checker.lean proves that acceptance implies a prefix and suffix
certificate and a representable subtotal at every split. For any
values within the declared bounds and any continuation, the checked
segment has the same outcome as the uncompressed sequence, including
its failure direction and handler tag. These theorems do not depend
on search optimality. We check the committed numerical planner in
isolation, with the original source and stream digests retained in
results.json. The adapter, shape normalization, Rust compiler and
compiler-to-machine correspondence remain outside the proof.
