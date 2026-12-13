# Whole language and consumer integration

Before measurement. Combine the small reviewed deltas after
bd1ebd09c and its fixture correction aa638b04d. Keep ordinary
compiler defaults, including no optional span batching or special
stack policies. Exercise signed identity, narrow residuals, endpoint
exclusion, guarded loop tails, aligned byte views and memory-efficient
dominance and variable forwarding. Test interactions in the resulting
single compiler, with unchanged source, ABIs, expected first panics
and external calls. Keep the default serial lowering order and
record adverse results or size increases. Compare the arithmetic,
compiler memory and developer-facing outcomes at their appropriate
boundaries. Measures are release execution counters including harness
overhead, compiled artifacts and independent timing samples.

Use the previous combined breadth tree for marginal execution and
the retained earlier campaign baseline for selected full-boundary
comparisons. Match the common arm against earlier receipts. Replay
generated inputs and inspect effects under broad host tests. The
upstream case for these changes depends on preserving behavior,
developer compatibility and size as well as steps and range checks.

## Results

The integrated compiler is 58f09a382. The 20 suites ran twice each
in ABBA order on Apple M4 Max, macOS 15.3.1, rustc 1.97.1, release,
one Rayon thread. Relative to bd1ebd09c, 1,402 of the 4,649 cases
used less estimated gas, 1,251 fewer steps and 998 fewer range checks.
Nine suites improved and eleven tied. No counter increased here. The
suite deliberately exercises affected transformations. These counts
do not estimate the fraction of real workloads that benefit.

A separate ABBA run across 738 active core tests reduced steps on
span equality (2,498 → 1,229), inverse with negatives (2,118 → 2,076)
and extended GCD (1,657 → 1,630). The rest tied. Three print tests
were ignored on both sides. Scoped Clippy and 603 release tests passed
across lowering, compiler, filesystem, semantic analysis, Sierra
generation, CASM lowering, Starknet, classes, examples and end-to-end.

## Cumulative application boundary

Two additional ABBA cycles per scenario use f8bc09b8f as the common
baseline. The two validation wrappers include deployment and assertions.
The SHA-256 account fell from 3,125,359 to 1,493,344 steps, 207,924
to 22,021 holes, 506,513 to 192,928 range checks and 4,340,622,515
to 4,106,245,809 estimated gas. Each arm made 4,524 SHA-256 calls. The
BLAKE2s wrapper fell from 462,057 to 376,174 steps and 61,744,950 to
51,053,580 estimated gas. Both had identical storage and context calls.
The much smaller proportional gas reduction on SHA-256 matters when
interpreting execution counters. These are test-runner estimates.

Marginal ERC20 transfer cost was 350 → 308 steps, 27 → 21 range
checks and 256,360 → 243,620 estimated gas. Reads, writes, events
and contract calls were unchanged. Seven class comparisons preserved
the ABI and selectors and passed the compatibility check. CASM words
were 4,795 → 4,613 for ERC20, 40,486 → 35,531 for SHA-256 and
45,074 → 36,020 for BLAKE2s. Compiled class hashes change.

## Reproduction

Run `python3 rounds/assembly/review.py`. With the three pinned release
trees in workspace/{previous,breadth,assembly}, each measured source
is listed in SUITES or MORE in the linked reviewers. Regenerate with
`python3 rounds/SOURCE OUT.json --baseline breadth --candidate assembly`,
adding `--application` for language/examples.py. Use flow/core.py for
corelib. Run consumers.py with a fresh JSON output to link the release
dependencies, followed by flow/{classes,signature,scaling}.py individually
with a fresh JSON output and `--candidate assembly`. The historical
scaling script raises on a changed read cost after saving its receipt.
The current reviewer checks that receipt against the entire independent
commerce record including every test and resource count.
