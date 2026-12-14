# Discard an unused core unit after Boolean selection

Before measurement. In compiler 929846111cfb9d0155c84fe78bb58f143d1dc73a,
the `backright` guard from [coincidentbool](../coincidentbool)
leaves one otherwise identical arm with a trailing construction of
`()`. The unit previously carried the payload of the Boolean constructor.
Propose to remove just that immediately adjacent constructor when its
sole use is the Boolean being removed and the chosen match binding is
dead. No arbitrary empty structure, destruct, hidden effect, live
payload or multiple use qualifies. Keep the old path for all other
cases, including shared conditions and observable branch differences.

Hypothesis. This will expose the final unnecessary equality without
changing either checked subtraction, its order, result or full failures.
Use an isolated child of solstice, named workspace/deadunit. Prove
the additional pure-unit rewrite. Recheck compiled numeric Sierra,
actual VM outcomes and costs including AP padding against the parent.
Keep adverse application and core results, mutation checks, unhandled
cases and any fallback outcomes separate from successful opportunities.
No claim about prover throughput.

## Rewrite and checks

Compiler 2b4856ffde5ce63e2dbf45dac11ddb9a075cdeeb changes just
the cleanup after a known Boolean selection. The existing selection
stays intact. The additional guard admits only a zero-input structure
construction of the actual core unit type, immediately before the
core Boolean, whose sole usage is its payload and with no uses of
the target binding. No call, even one returning unit, may qualify.

`Unit.lean` establishes erasure of those two unobserved bindings for
the selected arm with arbitrary prefix state and outcome. It includes
a negative instance with an observable binding. The compiler tests
exercise the matcher. The proof assumes that liveness, SSA, core
type identity and selected arm are classified correctly. It does
not cover those compiler analyses or the whole optimizer.

The compiler's initial lowering suite passed 132 tests. The final
change added one focused compiler test after that run. All three
focused order tests then passed, including the new one. Formatting,
Clippy and the pinned release build passed. The initial attempt to
exercise this late optimization at an earlier snapshot did not expose
the inlined subtraction pair. The final test uses post-baseline output.

On an Apple M4 Max running macOS 15.3.1 with Rust 1.97.1, Python 3.14.6
and Lean 4.36, interleaved A B B A captures and independent baseline VM
comparisons agreed. The 170-method arithmetic corpus has 930 and 920
recovered Sierra paths respectively. The merged compiler's residual
comparison on `backright` disappeared at every integer width. Both
original checked subtractions remain in the inspected i128 method.
The Lean generator closed 36 distinct source identities using
[translatedcheck](../translatedcheck). The additional observable
controls and row loops have concrete oracles only.

Of 52,936 paired calls, 32,656 had identical panic data and all
returned values agreed. The 6,656 controls in the first six methods
of `observed.cairo` preserved all measured costs. These include an
effectful, possibly panicking call returning unit, array writes,
a live Boolean, custom enum and distinct scalars. The decoder and
independent oracle distinguished 6,693 deliberate changes of typed
results, including omissions of individual array records and modified
panic data. The three empty successful arrays have no record to omit.

| Workload | Steps A → B | Sierra gas A → B | Range checks A → B | Holes A → B |
| --- | ---: | ---: | ---: | ---: |
| i128 signed minimum tie | 17 → 14 | unmetered | 2 → 2 | 10 → 11 |
| 1,024 rows, all equal, all unequal or mixed | 30,749 → 26,653 | 3,289,910 → 2,880,310 | 3,073 → 3,073 | 1 → 1 |
| 1,024 mixed rows then first subtraction fails | 30,766 → 26,670 | 3,291,680 → 2,882,080 | 3,074 → 3,074 | 2 → 2 |
| 1,024 mixed rows then second subtraction fails | 30,771 → 26,675 | 3,292,250 → 2,882,650 | 3,075 → 3,075 | 1 → 1 |

Across all calls 1,454 took fewer steps and none took more. In
particular all 1,419 successful scalar `backright` calls improved
steps while adding one hole each. The remaining 1,301 faults had
unchanged costs. No changes to range checks were observed. The 35
nonempty-prefix row batches each saved four steps and 400 Sierra
gas per completed row. These are targeted guards on compiled test
programs. Simulated gas here does not price an external transaction.

## Reproduce

The archived replay and symbolic checks use the same pinned parent
captures as [coincidentbool](../coincidentbool). The live commands
require clean local compiler trees and a matching baseline runner.

```sh
lean -j1 -DwarningAsError=true rounds/deadunit/Unit.lean
python3 rounds/deadunit/check_units.py prove
python3 rounds/deadunit/check_units.py check
python3 rounds/deadunit/controls.py

python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/solstice --runner-dir workspace/deadunitrun/vm
python3 rounds/deadunit/check_units.py capture
python3 rounds/deadunit/check_units.py live --runner-dir workspace/deadunitrun/vm
```

## Broader comparison

Across this release pair, all 59 language tests and 87 Starknet
tests had identical VM counters. The initial corelib script rejected
the baseline because it expected 737 passing tests. The integrated
baseline now also includes the word-join and constant-division test.
The existing 738-case harness accepted all 738 tests on both compilers
in A B B A order, with three pre-existing ignored print tests. No
resource counters changed. These suites establish no broad speedup.

```sh
python3 rounds/deadunit/suites.py

python3 rounds/language/examples.py workspace/deadunitrun/app-new.json \
    --baseline solstice --candidate deadunit --application
python3 rounds/flow/core.py workspace/deadunitrun/core-new.json \
    --baseline solstice --candidate deadunit
```
