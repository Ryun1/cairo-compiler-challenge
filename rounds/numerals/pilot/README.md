# Rejected broad projection

Compiler 76c04341bb0a2ee5c32e250b4d1e8b2ec226f0b5 allowed a literal
`NonZero<T>` to expose any integer payload including field values.
The normalized split pilot is its parent, 4d77e365d. The projection
pilot passed 223 Rust tests. Against 7778a7e5c its ABBA core run saved
steps for 55 examples but **15 regressed one step each**. 34 used more
memory holes. Reported gas rose in 28. Those tradeoffs warranted further
work despite strong radix-formatting gains.

In the local Starknet tests 86/87 passed on this version. The exact
gas assertion failed (`unchanged.txt`). To independently expose the
checks on both versions, `../gas.py` copies a temporary project and
forces the pre-existing failure diagnostic by using the same deliberately
wrong entry-point expectation (123456) on both arms. All four readings
in `diagnostic.json` agreed within a version. Call building (3,930) and
serialization (27,470) did not change. The entry-point checkpoint
dropped from 105,800 to 93,740.

For diagnosis only, in a disposable checkout at the same compiler
revision, changing just the expected value of that checkpoint from
105800 to 93740 retained the equality assertion. All 87 then passed
(`adjusted.txt`), but the test's total runner costs **increased** from
57,000 to 57,120 estimated gas and 5 to 17 memory holes compared to
the prior split pilot (`split.txt`). The checkpoint measures available
gas at a particular program point and does not represent total test
cost. No fixture adjustment was committed to the compiler. The three
text files are exploratory single runs. They are retained separately
from the paired release measurements.

The trial binaries and unadjusted source are kept in
`workspace/elisionrun/numerals-gas`. The stored compiler artifact keys
use `numerals` as that was the working directory when recorded. The
script `../gas.py` uses the retained checkout to repeat the independent
diagnostic. The `core.json`, `sections.json`, `arithmetic.json` and
`examples.json` files are direct A/B/B/A measurements of unmodified
sources. None of these pilot receipts should be used as final scores.

`trace.txt` is an excerpt from a temporary instrumented build of the
broad trial. It records estimates for debug span specialization. See
the round README for the diagnostic interpretation. The project and
projection files exactly matched the final emitted Sierra and CASM on
both arms. Their byte-identical copies are retained at the round root
and their original digests remain in `sizes.json`.
