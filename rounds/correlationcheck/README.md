# Replay the correlated scan against exact per-cut bounds

Before measuring. Compile the Rust certifier from a fixed git object
with overflow checks. Replay the returned endpoints against an
independent integer checker that constructs complete linear forms
from scratch at each split. Prove in Lean that acceptance supplies the
hypotheses of Correlated.sharedCheck. Check every seven-step stream
on a small alphabet plus longer examples, inputs with the same type
and independent identity, opposite directions and hosts near i128
limits. Reject mutations of identities, endpoints and bounds where
they invalidate a proposal. Preserve ordered stream digests. The
adapter and the identity and type mapping remain trusted.

## Result

At f23f9cc70fdbdd4ecb5fc77302541bb16705e81d the Rust planner
certified 9,512 of 49,156 programs. They include all 16,384
seven-operation programs on two inputs with either sign, 32,768
deterministic variable-size cases and four explicitly malformed
cases. All 7,527 unique normalized proposals passed an executable
Lean check at every split. All 30,111 constructed negatives were
rejected. These include altered endpoint claims, movement before
the start, movement past the end and replacing the operand of a
reversal with an independent input of identical type. They exercise
specific rejection conditions. They are not a fault probability.

Run `python3 rounds/correlationcheck/check.py` with Rust 1.97.1,
Lean 4.36 and the compiler commit available in workspace/candidate.
The capture and replay used Apple M4 Max. The driver extracts
correlated.rs and its companion types and compiles with Rust
overflow checking. It preserves source, stream, proof and result
digests. It normalizes the direction of each accepted sequence and
maps each source identifier to one of three independent nonnegative
variables or an immediate literal. The proof works for any number of
variables. The executable adapter exercises up to three.

Check.lean proves that acceptance implies the per-split mathematical
condition used in Correlated.lean and hence the original result or
first fault for any continuation under its assumptions. This is
translation validation of the numeric proposals in the replay.
It does not verify the Rust extractor, the binding of source operands,
the compiler's handler matching, or the full emitted instruction stream.
