# Avoid wide signed verification before it is needed

Before measuring. The core i128 multiplication takes absolute values,
uses a two-limb unsigned product, checks the high limb and then chooses
between two magnitude checks. The standard library's canonical operation
is a candidate for the same interval planner that already handles
narrower signed values. A typed product known to fit can use one
bounded multiplication and reconstruct its ordinary i128 output.
Restrict to the core implementation and the compiler's exact panic ABI.
Preserve operand evaluation and original checked behavior whenever
unproven. Explicit assumptions include the semantics of core I128Mul,
the Sierra casts, and correctly typed inputs.

Compare to 1acfaf9f2, including min×min, unequal widths, joins,
early overflow, failure then cancellation, aliasing, nested products,
user-defined operators and effects, repeated weighted totals, one
disabled target and ordinary applications. Measure bytecode separately.
Retain the cost of negative results and disallow changed panic data.

## Result

Compare 1acfaf9f2 and 2c20b00c8 on Apple M4 Max, macOS 15.3.1, one
Rayon thread. Two identical ABBA captures, a flat A/A control. Of 221
new cases, 216 improved on steps, gas, holes and range checks. The
remaining five did not change. Of the previous 287 product cases,
34 improved on all four counters and the rest were unchanged. No
counter changes in 318 signed, 185 branch, 146 application or 738
core cases. Formatting, scoped Clippy and 126 Rust tests passed.

| Complete weighted portfolio test | Steps | Range checks | Holes | Estimated gas |
|---|---:|---:|---:|---:|
| 96 rows | 13,185 → 3,012 | 2,592 → 192 | 2,024 → 1 | 1,722,960 → 314,540 |
| 256 rows | 34,945 → 7,972 | 6,912 → 512 | 5,704 → 1 | 4,588,560 → 832,940 |

The independent emitted program review identified an important limitation.
A direct tail return of the product alone can forward the entire panic
result and bypass this pattern. That control retains 161 words. No gain
is claimed for arbitrary i128 multiplication. This pass assumes the
standard semantics of core I128Mul and a correctly typed panic envelope.
Lean shows that every bounded result has zero high limb, is accepted by
the corresponding sign check and uniquely agrees with its field product.
It does not model resource exhaustion or verify the Rust matcher.

Run `python3 rounds/wideproduct/review.py`. To recapture, run fixtures.py
here, in signedmul, signed and signedjoins, plus language/examples.py
with --application and flow/core.py. Use fresh output paths and
`--baseline signedmul --candidate wideproduct` with both arms set to
signedmul for the control.
