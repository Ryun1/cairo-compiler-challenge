# Review and upstream adoption

## Pick one change

Start from the pinned Cairo commit. Write down the issue, the mechanism, one target metric,
the workloads where it should help and the cases most likely to regress. Name the affected
crates and the invariant owner. Keep source work, new compiler regression tests and any
necessary public API documentation together in the Cairo fork. Keep timing code and judge
changes in this repository. The benchmark accepts trusted committed source. Review patches
before running them, using isolated workers for external submissions.

## Compare

1. Run the same revision on both sides to assess local noise. Repeat on an idle host.
2. Run at least two independent A/B comparisons on that host. Keep every raw receipt.
3. Verify the machine, tools, source trees, input digests, downstream dependency resolution
   and sample order. Compare improvements case by case. Each invocation runs A, B, B, A.
4. Require bit-stable deterministic counters within each arm. For wall time, CPU and RSS the
   screen checks both opposing pairs against the larger of 3% and the relative spread of
   the two control observations. Require the effect to exceed the same-code noise observed
   in step 1 as well. A single comparison gives a screening signal only.
5. Investigate every regression in another workload, code size, peak memory, execution gas,
   range checks, memory holes or Scarb builds. Do not pool incomparable metrics. Confirm
   uncertain timings with longer independent runs and report the distribution.
6. Run the changed owners' tests, the upstream Rust formatting and Clippy scripts, corelib,
   end-to-end compiler and relevant compatibility gates on the actual submission tree.
   A reviewer independently reproduces the exact patch and records any open questions.

## Assurance

The Lean guard checks the arithmetic of two division constraint systems for every u32
input and arbitrary natural witnesses. In the gap template, three 128-bit checks constrain
r, the gap between r + 1 and 12289, and q. In the shifted template the second check constrains
r + 2^128 - 12289. Both impose x = q × 12289 + r in the Cairo field.
The judge compares the entire emitted CASM text for this fixture with the reviewed
templates, including the hint, range-check offsets and return sequence. The mapping from
instructions to the model is manually reviewed. CPU semantics, general lowering, gas
accounting and the rest of the compiler remain separate proof obligations.

For a new lowering, supply its preconditions, soundness, completeness, side effects and
costs. Add independent output and rejection vectors. Extend formal coverage and review the
template in a separate judge change before accepting results. For caching, scheduling or
incremental changes, compare cold and warm outputs, diagnostic locations and edit
sequences against fresh builds. Rebuild historical Sierra classes under each supported
policy before proposing a backend change that affects compiled hashes.

## Bring the work upstream

Capture the staged index against the fixed base, including tests. Reapply it to a clean
checkout and compare the resulting Git tree with the printed tree. Keep unrelated ideas in
separate upstream commits. A reviewer should be able to take the Cairo patch without the
challenge directory or any new benchmark dependency.

When upstream advances, record a new challenge pin in a separate judge revision, regenerate
reviewed dependencies if necessary, rebase the candidate, and re-run both arms. Compare
against the new upstream base. A patch applying cleanly is only the first check.

Include the exact upstream base, fork head, replayed tree, patch hash, tests, input version,
host, paired measurements, downstream effects, proof scope and rollback in the proposed
Cairo PR. Record the maintainer's decision and the merged upstream SHA in the submission
record. Refresh the reference only after review.
