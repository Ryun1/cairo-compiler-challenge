# Close newly constant branches after late comparison elimination

Before measurement. Independent symbolic replay found an unreachable
panic continuation in reverse equality after checked subtraction at
4c02e13a8. A literal boolean passes through a negation and match after
the last late ordering phase. The original comparison is gone but the
result still occupies VM instructions and class words.

After applying order proofs, close adjacent single-use enum constructors
and matches, including a negation of a typed core boolean. Forward
the original payload to the correct arm only when its type matches.
Check selector identity, arm uniqueness and original use counts. Never
drop a still-live condition or skip an effect in the retained path.
Keep the existing validation and fail closed. Measure code growth and
counter increases. Scope the first experiment to functions actually
modified by the order pass. Include negative controls for shared
conditions, side effects, invalid data and externally observable returns.
Require mechanical proofs, exact comparison of bytecode paths, A/A and
repeated interleaved ABBA over prior and new workloads, isolated
applicability and broad application and core tests.

## Outcome

Release 4c02e13a8 → c7ec31b1e. Apple M4 Max, macOS 15.3.1,
Rust 1.97.1, one Rayon thread. The fresh A/A control and two ABBA
runs agreed. All 368 new effect and observer controls were neutral.
Across the 2,867 previous translation cases 220 use less gas, 40
take fewer steps, 206 reduce holes and ten increase holes. All other
prior suites and 737 selected core tests retain identical counters.

The independent replay checks 46,240 typed arithmetic calls and
21 roster cases. In the affected reverse-subtraction group, 873 of
2,720 calls reduce steps. Total steps are 55,627 → 53,434.
Holes are 26,560 → 19,992, with 200 increases and 2,472 decreases.
Checks stay at 6,027. Every other group retains identical counters.
Ten compiled method bodies shrink across all five widths, by 20
words for unsigned and 22 for signed types. The remaining 160 have
the same size. The symbolic path set shrinks from 970 to 960 with
36 distinct goals. The separate Lean proof addresses the constructor,
negation and effects. These models do not verify Rust extraction.

Run `python3 rounds/guardtails/review.py` from the challenge root.
Use the translated reproduction procedure with the two release
trees workspace/translated and workspace/guardtails. Add fixtures.py
for the local control and repeated ABBA. The pinned VM replay uses
the original typed oracle in translatedcheck and verifies continuity
of names, words and revisions. To repeat the live execution use
`python3 rounds/userreplay/replay_user.py prepare --baseline workspace/translated --runner-dir FRESH`
then `python3 rounds/guardtails/replay.py live --runner-dir FRESH`.
A runner linked to a different control failed the identity check and
was excluded. All 79 scoped unit tests, lint and format passed.
The five-patch chain through close.patch produced tree
049ba1f13ab30b35756172ea897b0c4db07d8d59.
