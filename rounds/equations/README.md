# Differential signed equations

Before measurement. Compare the signed return compiler 0c9651fc5
against the composed signed identity, product, endpoint and residual
work. The input generator uses no compiler ranges or recognizers.
Re-evaluate with Python integers after each operation in source order.
Test both observed wrapped values and exact first failure messages.
Include equal-but-distinct bases, genuinely distinct bases, multiplication,
join and effect barriers, expressions at the two exceptional points,
one vs two exceptional values, commuted products, full-width signed
variables and one prior successful overflow test whose output is used.

Run a frozen same-binary control then 3,072 independent deterministic
seeds of 64 tests each in ABBA order. Require all four invocations to
pass their own expected value or panic, stable per-test counters under
repetition, provenance checks and exact source replay. Record regressions
on returning and failing paths. This is a generated arithmetic distribution,
not a representative selection of deployed contracts.

## Completed differential run

On Apple M4 Max, macOS 15.3.1, Rust 1.97.1 with one Rayon thread,
all 196,608 generated programs agreed with their host expectations
on 0c9651fc5 and 7972960fe, including 52,343 exact expected failures.
All 3,072 ABBA repetitions were stable. The cost comparisons below
count each test once.

| Observation | Returned with lower cost | Panicked with lower cost | Increased |
|---|---:|---:|---:|
| Steps | 46,917 | 5,513 | 0 |
| Estimated gas | 46,917 | 11,722 | 0 |
| Range checks | 46,917 | 3,248 | 0 |
| Memory holes | 18,174 | 8,803 | 0 |

The suite totals move from 7,912,788 to 7,640,246 steps and from
957,309,640 to 914,869,200 estimated gas. The distinct-input and
join controls were unchanged. The generator overrepresents boundary
values. These totals only describe this corpus.

Run `python3 rounds/equations/replay.py` to regenerate the inputs,
verify both compiler pins through the intervening releases and
recompute counts from the compressed records. A second pass on
the archive agreed with review of the individual records. To run
new compilations, invoke stress.py with `control` or `experiment`
and a new working directory for each, using the signedreturn and
residual worktrees at the pins in the archived manifest.
