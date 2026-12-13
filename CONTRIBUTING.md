# Submissions

Work in a fork of Cairo. The challenge holds the fixed experiment and the review record.
One submission should answer one engineering question. Choose a performance change,
a correctness fix, an assurance improvement or an independent reproduction.

Use [the tasks](TASK.md) and [review criteria](REVIEW.md) to define the experiment.
State a hypothesis before testing. Include a small failing case for a fix or a negative
control for a new guard. Explain the expected behavior for accepted and rejected inputs.

## Submission record

- Name the author, reviewer, affected upstream owner and motivating issue.
- Record the pinned baseline, fork SHA, compiler-only patch SHA-256 and replayed tree.
- Specify the target workload, invariant, unit and expected tradeoffs.
- List the commands, toolchain, model and test coverage, and any unverified assumptions.
- Link the same-build control, both comparison receipts and all observed regressions.
- Describe the effect on Scarb and other consumers, including unsupported configurations.
- Record the adoption decision, merge or rejection reason, and rollback.

For independent review, reproduce the submitted tree before benchmarking and attach an
independent result. Record authorship when composing contributions. Keep judge and fixture
changes separate from implementation submissions. Upstream publication requires explicit
authorization.
