# Check merged Boolean and continuation folding

Before measurement. Use the same original compiler and VM as
[coincident](../coincident). Candidate integration
929846111cfb9d0155c84fe78bb58f143d1dc73a in workspace/solstice
contains other changes in addition to both Boolean and coincident
tail simplification. Compare the actual result to both translated
and coincident using the same arithmetic inputs, with an explicit
interest in backright where a boolean match survived.

Require both preceding checked subtractions and exact panic labels
to remain. Determine whether a now-unused unit construction inhibits
the outer comparison simplification. Check all widths symbolically
where supported. Retain any adverse or unrecognized outcomes.
These results cannot isolate the interaction of two passes from
the other changes in the integrated compiler.

## Result

A B B A captures agreed on Apple M4 Max, macOS 15.3.1, Rust 1.97.1,
Python 3.14.6 and Lean 4.36. Baseline named and numeric Sierra and CASM
matched the standalone baseline exactly. Reconstructing all 170 arithmetic
methods found 970 paths on the original compiler and 930 on the integrated
release. The Lean checker accepted 42 distinct source identities. No
statement remained outside the constant-filtered traversal for any of
the ten integrated modules. See [translatedcheck](../translatedcheck)
for the typed model and its trust boundary.

The shared original VM agreed on all 16,320 paired executions, including
7,509 complete panic payloads. Compared with the standalone coincident
release, all five control families kept the same steps, holes and range
checks. Across the 2,720 `backright` executions, 873 needed fewer steps
and none more. Holes decreased on 2,472 and increased on 200. Range
checks stayed the same. An i128 tie at the signed minimum took 21, 21
and 17 steps respectively on the original, standalone and combined
versions. Each took two range checks and had ten holes.

The i128 output still contains the two original checked subtractions.
The combined version has removed the Boolean negation, enum match and
their unreachable continuation. All ten integer widths still have
identical observable tails on both edges of the remaining equality.
On a separate inspection of the corresponding public i128 method,
the true edge alone had a trailing unused unit constructor before
packing the result. This observation motivates the
[dead unit follow-up](../deadunit). No performance claim is made about
general applications from these targeted cases.

## Repeat

Run from the challenge root. The first commands need only the archived
outputs, Python and Lean. Release CLIs are needed only for capture.
Use the cached runner from the preceding round or create it once from
a complete baseline release.

```sh
python3 rounds/coincidentbool/integration.py check
python3 rounds/coincidentbool/integration.py prove

python3 rounds/coincidentbool/integration.py capture
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/translated --runner-dir workspace/coincidentrun/vm
python3 rounds/coincidentbool/integration.py live \
    --runner-dir workspace/coincidentrun/vm
```

The archived checks compare actual Sierra and textual assembly under
the existing release toolchains. The symbolic proof uses recovered
Sierra semantics and typed inputs. It does not justify arbitrary hint
choices, arbitrary resource limits or the compiler implementation.
