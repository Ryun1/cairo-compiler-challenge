# Advance a checked cursor through one complete record

Pre-implementation hypothesis. A private loop that begins at zero
and advances an unsigned index by a constant stride can consume
ordered projections within a record by advancing an immutable span.
The loop-carried suffix must equal the original snapshot with exactly
the index prefix consumed. Require a unique entry, a checked step,
and a successful read of every offset in ascending order on every
back edge. Replace each indexed read in place, keeping its evaluation
point, original miss continuation, any earlier exits, explicit effects
and all checked arithmetic. Never assume a span fits a u32 length.
Avoid altered metering policy. Compare only resource-insensitive
programs under sufficient gas, retaining the preceding metering
counterexample as a separate regression.

Start with explicit increments and consider integer-range projections
when the same inductive argument applies. Reject inconsistent strides,
bypassed reads, cursor aliases, resets and reordered offsets. Cover
zero, one, two, many, partial tails, conditional exits, distinct panic
payloads and stepped lookup failures. Measure a generated dispatcher,
language and corelib relative to equinox c8dca1b63 with paired release
counters. Include exact emitted artifacts, a formal cursor model,
unsupported backend checks, and disclose cost and size regressions.
