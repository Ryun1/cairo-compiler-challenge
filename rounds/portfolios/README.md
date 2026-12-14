# Compose record reads, updates and prices

Before generating trials. Compare solstice to zenith on fresh source
shapes across all enabled passes. Include sparse projections, first
missing data before another failure, both counted and for reductions,
full and checked multiply, dynamic division, narrowing and truncated
inputs. Preserve the exact return or panic using independently
generated host expectations. Run a same-code control then repeated
interleaving in 1,024 programs with 64 cases each. Check every seed,
pin the generator, challenge digest continuity, preserve short-input
and deployability tradeoffs separately. These are deliberately
constructed inputs for cross-pass validation.

## Results

The setup control first rejected a discarded Option. The driver
now binds its value explicitly. The A/A calibration then passed,
followed by 65,536 ABBA cases on Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. Every expected output or first
failure matched across 17,726 panics and 47,810 successes.

| Outcome | Steps | Estimated gas |
|---|---:|---:|
| Return | 6154621 → 5352209 | 711026060 → 608538950 |
| Panic | 2609685 → 2395552 | 326865160 → 298018130 |

Counting each case once, 26,057 returns and 9,802 panics saved
steps. 118 successful cases added up to six steps, 616 added up
to 740 gas, 731 added up to two range checks, and 6,564 added
up to five holes. No measured resource rose on a failing case.
These are generated portfolios, with no production weights.

Run `python3 rounds/portfolios/replay.py` to validate the stored
interleavings, generator, per-input expectations and totals. An
independent offline pass reproduced the original archive report.
