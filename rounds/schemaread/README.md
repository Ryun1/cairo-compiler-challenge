# Expose profitable multi-field readers

Pre-implementation hypothesis. Some ordinary derived Serde record
decoders survive as function calls. If the caller immediately narrows
a complete small record, the callee's checks and caller's checks can
be evaluated together after bounded inlining. Require a straight
scalar reader, an ordinary default-policy call, a returned cursor
and two or more eligible primitive conversions. Preserve every
original exit via the ordinary lowering mapper. Exclude dynamic
records, mixed side effects, altered cursor visibility, user overrides
and non-narrowing schemas where specialization would duplicate code.
No public ABI, new Sierra operation or network change is required.

Compare against the selected interleaved-cast compiler, with malformed
late and early values, exact visible cursor checks, user-defined
codecs, explicit no-inline, ordinary typed records and generated
contract dispatch. Check compiled class size, metered counters,
including empty and non-benefiting readers, and aggregate repeated
invoice or exchange work. Reinspect emitted programs, independently
verify selected arithmetic and pointer paths and rerun standard
controls before qualification.

## Held after a counterexample

Do **not** integrate `4532157416b1fed9869670589f347c314583d12b`.
The reference is `e7cdd95e74e0a938e307aa14aace31d69890d495`.
The standalone test observation.cairo sees 974,510 become 977,550.
That site observes the gas counter outside a withdrawal boundary.
The independent [metering experiment](../meterpolicy/README.md) also
reproduces a branch on an allowed reserve in a separate helper. It
changes the successful return from zero to nine. Restricting inlining
to terminal parser functions would still miss an observer in a caller.

The first A/B release pilot in rejected.json, on Apple M4 Max,
macOS 15.3.1, covered 215 VM tests and four separate dispatcher
controls per arm. It predates the failing probe. A 512-record batch
used 59,614 → 47,838 steps, 8,324 → 6,788 range checks and 7,178,870
→ 5,601,910 estimated gas. There were 14 increases in memory holes.
The active class used 756 → 723 serialized Sierra words and 1,589 →
1,476 CASM words. The cold class and all 12 guard cases matched.
These single-pair observations document the rejected experiment.
There is no qualified performance result or broad candidate gate.

Run `python3 rounds/schemaread/check.py --reference-proof` to check
the negative receipts, replay the two reference CASM programs with
independent hint checks and verify the mathematical rule in Lean.
The model covers field ranges and cursor semantics. It omits gas
observations. There is no O bytecode proof. The stored pilot driver
includes the additional failing probe so a new full run should stop.
Use the adjacent meterpolicy reproducer for interleaved, no-build
reproduction of the counterexample.
