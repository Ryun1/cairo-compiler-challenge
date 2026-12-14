# Nonnegative roots and observable prefixes

Before measurement. Generate 512 groups of 64 deterministic
programs for zenith against balanceform. Compare A/A and ABBA.
Evaluate every primitive independently with Python integers and
check success or the exact first error. Include variable identity
versus value equality, repeated operands and shared producers,
the opening used again as a debit, unrelated subtractions and
recovery after initial underflow, published partial balances,
a caller error barrier and both ends of the u128 domain. The
oracle must evaluate the source order, with no reuse of compiler
coefficients. Keep every differential record and verify from
reconstructed sources. Report failures and per-counter regressions
even if the aggregate improves.

## Observations

The original 077c9d25b and d1e8c021d matched the independent
oracle for 32,768 programs including 19,761 expected failures.
All four executions in each comparison were stable. The machine
was an Apple M4 Max, macOS 15.3.1, Rust 1.97.1 with one Rayon
thread. Replaying the compressed archive regenerated the same report.

| Outcome | Steps A → B | Estimated gas A → B |
|---|---:|---:|
| 13,007 successes | 674477 → 424000 | 91296200 → 64681620 |
| 19,761 panics | 801725 → 769664 | 136703280 → 93465370 |

Successful execution used fewer steps on 8,515 programs and
never more. 7,343 used fewer range checks. 6,589 used more
holes, by at most four. On failures 4,391 used fewer steps,
7,166 used more, up to 17 extra steps. 6,680 failures used
more range checks and 60 used more holes. No gas estimate rose.
The totals count each program once and depend on the mix of
test inputs. Late detection of an early failure is a real cost.

From the challenge root run `python3 rounds/balancegraphs/replay.py`
to regenerate the source digests and recompute all categories,
including the original same-binary control. See balanceform for
compiler patches and balanceproof for separate instruction checks.
