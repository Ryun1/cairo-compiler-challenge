# Reproduce the application comparison

Use the pinned toolchains and setup in the [challenge README](../../README.md).
Keep benchmark output in a new directory. The compiler resides in the
local Cairo fork. `perf/budget` is the selected line. Its parent
`perf/application` is the comparison with unrestricted post-specialization
hash folding. For rollback, switch the consumer back to the previous
compiler and its matching class artifacts. No upstream refs were changed.

| Role | Commit |
|---|---|
| Fixed upstream | `5972a12ede7ef3e197da187f10c5ff20ca47278b` |
| Previous fork | `f8bc09b8fd32a6452fe9d41485df1f833f7223a9` |
| Before the storage and division passes | `21f6122dc` |
| Application candidate | `9b9d9d6cd` |
| Selected | `0068638b66b764fbbace91b2090c4d75f74df4ce` |
| Jezero inputs | `43eb5c4cdb424fe5ca18fadb52fbabe0d2b13aeb` |

Run from the challenge root. The review reads the already materialized
upstream benchmark pins in workspace/base and otherwise uses checked-in
receipts. It rebuilds the small Lean proofs and checks sample order,
compiler identities and counter equality. The fixed judge may issue a
hold for an earlier rejected experiment. A hold stays in the review log.

```sh
python3 -m unittest discover -s tests
python3 rounds/flow/review.py
python3 rounds/flow/summary.py
python3 challenge.py qualify rounds/flow/{control,budget-one,budget-two}.json
```

## Clean reconstruction

For a fresh challenge clone with the local fork available, first run
`python3 challenge.py setup`. The historical worktree names below are
used by the experiment scripts. Some were reused after recording an
earlier revision. Always check the receipt's commit and tree before
reproducing a particular comparison.

```sh
mkdir -p results/recheck
git -C ../cairo-fork worktree add --detach "$PWD/workspace/previous" f8bc09b8f
git -C ../cairo-fork worktree add --detach "$PWD/workspace/refine" 0068638b6
git -C ../cairo-fork worktree add --detach "$PWD/workspace/shared" 21f6122dc
for tree in previous refine shared; do
  (cd "workspace/$tree" && cargo build --release --locked \
    -p cairo-test --bin cairo-test -p cairo-compile --bin cairo-compile \
    -p sierra-compile --bin sierra-compile -p tests --bench ls_reexec)
done
(cd workspace/refine && ./scripts/rust_fmt.sh && git diff --exit-code &&
  ./scripts/clippy.sh && cargo test --release --locked -p cairo-lang-lowering \
    -p cairo-lang-sierra-generator -p tests --lib --test e2e_test)
```

The recorded release gates passed 78 lowering, 74 Sierra-generator and
47 end-to-end tests. The generated application patch replays from upstream
to tree `78938c4b9b2d6043b7a96afca028cdef05531a7a` after omitting the
fork's research directory. SHA-256 is
`1f6ff0ef03431a3328e2360f99d8adeafcd88a1b8dbc6ce44057ff1b7186fd30`.
The 22-commit series from the previous compiler preserves the individual
changes. Both passed Git's apply check. In a separate temporary clone,
applying all 22 commits with git am reconstructed the exact tree
`8429e84c38a242e6a4a6c1ca766ad9bef443d044`.

The local results directory also contains budget.bundle. It includes
the fork history from the upstream pin, with SHA-256
`46a5894f8c38f1fa4e1911d8e1fa1af79bec80f0169388eaa0ffe8af59d74319`.
The bundle was verified and imported into that temporary clone. The
bundle, patches and raw campaign output are ignored local artifacts.
The durable source is the Git branch in the sibling cairo-fork repository.

```sh
python3 challenge.py capture --candidate workspace/refine --compiler-only --out results/recheck/budget.patch
git -C workspace/base apply --check ../../results/recheck/budget.patch
git -C workspace/refine format-patch --stdout f8bc09b8f..HEAD >results/recheck/budget-only.mbox
git -C workspace/previous apply --check ../../results/recheck/budget-only.mbox
```

## Execution, code size and proofs

The Jezero checkout must contain the Git object in the table. Its working
tree is never copied. The signature driver selects the reference-vector
tests and the requested hash. The class driver omits test features.

```sh
out=results/recheck
for tree in previous refine; do
  for driver in signature classes staking footprint; do
    python3 rounds/flow/link.py "workspace/$tree" "workspace/$tree-$driver" "$driver.rs"
  done
done
python3 rounds/flow/link.py workspace/shared workspace/shared-footprint footprint.rs
python3 rounds/flow/payments.py --baseline previous --candidate refine "$out/vm.json"
python3 rounds/flow/scaling.py --candidate refine "$out/scaling.json"
python3 rounds/flow/chain_check.py --baseline previous --candidate refine --full --mixed --guards "$out/cumulative.json"
python3 rounds/flow/core.py --baseline previous --candidate refine "$out/core.json"
python3 rounds/flow/short.py --candidate refine "$out/short.json"
python3 rounds/flow/signature.py --candidate refine "$out/sig.json"
python3 rounds/flow/classes.py --candidate refine "$out/classes.json"
python3 rounds/flow/footprint.py --candidate refine "$out/size.json"
python3 rounds/flow/hashes.py --candidate refine "$out/hashes.json"
python3 rounds/flow/divisor.py --baseline previous --candidate refine "$out/divisor.json"
python3 rounds/flow/divisor.py --chain --baseline previous --candidate refine "$out/limbs.json"
for driver in branches split residue; do
  python3 "rounds/flow/$driver.py" --candidate refine "$out/$driver.json"
done
```

The cold build probe reuses the exact drivers in budget-classes.json.
Run `python3 rounds/flow/class_times.py "$out/class-times.json"` on
the measurement host. Rebuilding a standalone driver in a different
temporary directory can change its executable digest.

The supplementary arithmetic stress uses workspace/diagnostics at
`9b9d9d6cd` and the previous fork. Build its release cairo-test first.
The raw data are in ignored results/flow-limbs. The compact summary
records a digest of the raw file. The selected revision replays every
input and compares the full VM counters. The longer campaigns likewise
keep raw JSONL and trial files under results/ and store compact hashes
and counts here. `summarize.py` recomputes them from the raw records.
The policy search uses the first flow-sensitive revision `385c69631`,
not the selected binary.

## Staking and Scarb

`staking_setup.py` fetches only the three pins in the upstream benchmark
when they are absent. The comparisons themselves are local.

```sh
python3 rounds/flow/staking_setup.py
python3 rounds/flow/runtime_staking.py --candidate refine "$out/staking.json"
python3 rounds/flow/link.py workspace/refine workspace/refine-direct staking_edit.rs
python3 rounds/flow/direct.py "$out/direct.json"
python3 challenge.py bench --candidate workspace/base --out "$out/control.json"
python3 challenge.py bench --candidate workspace/refine --out "$out/one.json"
python3 challenge.py bench --candidate workspace/refine --out "$out/two.json"
python3 challenge.py qualify "$out/control.json" "$out/one.json" "$out/two.json"
```

The supplementary Scarb repeat requires the exact downstream binaries
recorded in the previous and selected screens. On the measurement host
use `python3 rounds/flow/scarb.py "$out/scarb.json"`. On another machine
generate its own reference receipts before interpreting latency.
