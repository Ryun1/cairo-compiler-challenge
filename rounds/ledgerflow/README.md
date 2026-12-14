# Mixed control and state propagation

Before measurement. Exercise the interaction of order propagation,
typed casts, temporary arrays, repeated updates and inlining on the
combined c3f906e73 relative to af2058f56. Check exact returned state
and panic payloads against Python integers, not just agreement between
the compilers. Vary signedness, widths, aliases, min/max values and
selected paths. Include cases where the inputs are read through a
local span, a field element or a conditional. Keep sibling branches
and effects that make an overoptimistic selection observable.
Test 2,048 deterministic seeds with 64 cases per seed. Require A/A
and reproducible A B B A counters. Record successful and exceptional
executions separately and retain increases. Do not count partial runs
as completed. No end-to-end proving inference.

## Result

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread.
All 2,048 seeds completed ABBA and the archive replayed identically.
Of 131,072 checks 26,606 originated exact panics. The two releases
matched the expected outcome on each arm. Ordinary successful calls
here are generated programs with artificial distributions.

| Counter | Lower on success | Lower on panic | Higher on success | Higher on panic |
|---|---:|---:|---:|---:|
| Steps | 52,700 | 18,797 | 0 | 0 |
| Estimated gas | 74,108 | 18,797 | 0 | 0 |
| Range checks | 13,798 | 677 | 0 | 0 |
| Holes | 61,490 | 13,594 | 2,637 | 332 |

Increases are at most one hole. The first observed extreme on
replay can be inspected by seed and case in the output. For the
12,338 successful array cases total steps change from 403,601 to
217,954. All 16,384 sibling successes retain 512,917 steps.

Run `python3 rounds/ledgerflow/replay.py` at the challenge root
to check all generated source digests, baseline and candidate
counters, checksums and continuity with the earlier release.
Use stress.py control and stress.py experiment with fresh directories
to generate new measurements on the pinned release CLI pair. The
archive carries exact counts and hashes. Replaying it checks recorded
evidence without invoking the Cairo VM again.
