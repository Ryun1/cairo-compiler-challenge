# Keep nonempty array arguments on recursive edges

The loopfamily profiler found a separate issue. A 256-item array
passed through two specialized loops spent 97,792 steps in array
append operations. Replacing the indexed read by a moving snapshot
happens to stop the compiler from rebuilding that argument at every
iteration. The same problem can occur when the input cannot be
consumed in order, for example when searching a constant table
or reading an indexed permutation.

Before measurement. In a recursive specialization, if the callee
would reconstruct the same nonempty array constant as its caller,
keep the original runtime argument. Do so inside snapshots, enums
and structs without partially committing speculative arguments.
Leave initial specialization, empty arrays and scalar operands
available. Preserve the safety gate against changing arguments
on the recursive edge. Inspect the emitted code and actual profile,
including the possibility of lost folding of a small constant index.
Cover arrays of several sizes, mixed tuples, invalid lookups, empty
and short calls, and runtime controls. Check the parameter projection
and rematerialization count in Lean. Use unchanged ordinary workloads
and report any regressions. Baseline is the combined zenith release.

## Scale extension before measurement

First pilot exposed repeated reconstruction on a 512-item unsuccessful
search. Keep that sample. Extend the same lookup to 1,024 and 1,536
literal elements. Compare the exact same check with a first-item
success and the same table provided at runtime. Record the operation
counts including any regressions, and keep this scaling example
separate from ordinary contract or runtime input claims. Also inspect
one short case and a constant-index call that the compiler may fold
entirely. Prioritize preventing repeated materialization over tiny
searches when the two conflict.

## Refinement before a second build

The nonempty rule in trial.patch discarded a useful specialization
on the existing one-element snapshot test. A single pilot of 120
focused cases also found nine step regressions, all on lengths 1–4.
Keep the pilot, preserve that small-array path (up to four literal
elements), and repeat the identical measurements. Four is an empirical
policy boundary for this backend, independent of semantic validity.

## Holdout before measuring the cutoff

The new policy eliminated the nine short regressions on the
existing test set in a second pilot. Run additional lengths 5, 6,
7, 9, 10, 11, 12, 13, 14, 15 to cover the cases closest to the
cutoff and odd table sizes. Keep results separate from the original
120. Include opposite-end reads and an always-held index.

## Results

The first uncommitted rule in trial.patch (on 077c9d25b) and its
single A/B pilot in pilot.json are retained as rejected evidence.
That run also failed a pre-existing wide-product assertion, addressed
separately by [productcheck](../productcheck/README.md). Apply only
table.patch after 9e3ad2090 for the selected implementation at
56f4b467c. The original snapshot test is unchanged. Formatting, Clippy
on lowering and compiler, and 177 release library tests passed.

Measured on an Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon
thread, comparing 077c9d25b to 56f4b467c with an A/A control and
two independent matching A/B/B/A runs. The table is constructed by
a literal and the key is absent in all three rows.

| Table entries | Steps before | Steps after | Estimated gas before | Estimated gas after |
|---|---:|---:|---:|---:|
| 512 | 535,062 | 11,293 | 53,577,850 | 1,200,950 |
| 1,024 | 2,118,678 | 22,557 | 212,011,130 | 2,399,030 |
| 1,536 | 4,750,870 | 33,821 | 475,302,010 | 3,597,110 |

An isolated profile of the 512-item case assigns 262,144 → 512
steps to array_append and 265,743 → 4,114 to store_temp. Matching
at the last index instead uses 533,487 → 12,287 total steps.
The fixed-index loop remains at 9,765. Passing the table in from
outside leaves all 360 public calls unchanged through length 4,096.
The module is 148 assembled words in both builds. A caller-supplied
1,536-item miss uses 33,823 steps in both. The 140.5× result above
is specific to repeated literal construction.

* Of the original 120 cases, 42 take fewer steps and cost less gas,
  none increase and 32 require one more range check.
* Of 100 extra small tables, 59 improve and a partial length-five
  read costs two additional steps and 200 gas. There are 26 cases
  with one additional range check.
* Of 231 multi-loop tests, 72 use fewer steps. One costs two more
  steps and 200 gas, three have one extra hole and one uses an
  extra range check. The other six earlier suites and 738 core tests
  preserve all counters.

The Lean argument covers reconstruction with a fixed set of
specialized parameters, including order, arity and continuation
results. It counts avoided large-table appends abstractly. The
compiler classification, cutoff policy and actual step counts are
separate implementation and measurement questions.

Run review.py, runtime.py and costs.py with Python 3.14. For new
measurements build the indicated release CLIs in workspace/zenith
and workspace/rematerialize. Run each generator listed in review.py
with a fresh output path, --baseline zenith --candidate rematerialize,
adding --application for language/examples.py. Run flow/core.py with
the same pair. Repeat the focus control with zenith on both sides.
Use runtime.py capture and costs.py capture in a fresh evidence
directory with the same layout. The runtime checker also accepts
live to rerun the retained program images.
