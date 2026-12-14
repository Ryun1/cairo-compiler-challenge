# Cairo compiler research checkpoint

The [compiler fork](https://github.com/starknet-innovation/cairo) now includes all four
branches below on `main`. The measurements and proofs refer to the individual revisions.

The [Equinox compiler](https://github.com/starknet-innovation/cairo/tree/c8dca1b63e233152403504109340fd9989e9f4c2)
is based on [upstream 5972a12ed](https://github.com/starkware-libs/cairo/tree/5972a12ede7ef3e197da187f10c5ff20ca47278b).
Use [the direct upstream comparison](../stock/README.md) for cumulative
resource measurements. The [integration review](../equinox/README.md)
compares against an earlier optimised compiler. Those deltas overlap.

| Compiler branch | Scope | Evidence |
|---|---|---|
| [perf/equinox](https://github.com/starknet-innovation/cairo/tree/perf/equinox) | Integrated candidate, 633 library tests and 112 example and end-to-end tests passed | [Measurements](../equinox), [instruction checks](../releaseproof), [full-width quotient proofs](../fullquotient) |
| [perf/branchsum](https://github.com/starknet-innovation/cairo/tree/perf/branchsum) | Follow-up on arithmetic identities across branches | [Runtime calls](../branchsum), [65,536 generated cases](../reconcile) |
| [perf/editable](https://github.com/starknet-innovation/cairo/tree/perf/editable) | Independent file invalidation experiment | [Editor measurements](../editable), [earlier first-edit regression](../bulkrefresh) |
| [perf/mixed-mul](https://github.com/starknet-innovation/cairo/tree/perf/mixed-mul) | Independent full-width multiplication experiment | [Arithmetic and vault comparisons](../regions/mixedmul) |

The follow-ups have separate baselines. Their savings cannot be added
to those of the integrated compiler. No performance number here measures
end-to-end proving time. Code that observes gas availability or reserve
success needs separate review. See the [counterexample](../meterpolicy).
The proofs cover specific rules and emitted programs. The full compiler
remains a research fork.

## Recover the development history

The [Git bundle](compiler.bundle) preserves 204 local branch tips and
300 commits beyond the parent, including isolated comparisons and rejected
pilots. SHA-256 is
`e5672de1fca6bf250fa368eaab34cd5858e53cbdea4ff26d688090106d916be8`.
The bundle was restored into a separate repository containing only
the pinned parent. All branch names and commit IDs matched.

Run from the challenge root. The following imports the archive under a
separate namespace in a fresh Cairo checkout.

```sh
git clone --no-checkout https://github.com/starknet-innovation/cairo.git cairo-history
bundle="$PWD/rounds/adoption/compiler.bundle"
git -C cairo-history bundle verify "$bundle"
git -C cairo-history fetch "$bundle" 'refs/heads/*:refs/remotes/checkpoint/*'
git -C cairo-history switch --detach refs/remotes/checkpoint/perf/equinox
```

The [ordered patches](README.md) provide a smaller review path with no
need for the development history. To replay stored results, run the
following from this repository with Python 3.11 or later and Lean 4.36.0.

```sh
python3 -m unittest discover -s tests
python3 rounds/stock/review.py
python3 rounds/equinox/review.py
python3 rounds/branchsum/review.py
python3 rounds/reconcile/replay.py
python3 rounds/editable/verify_edit.py
```

## Incomplete experiments

* [Long division](../longdivision) at `perf/longdivision` (5c22f4848)
  has a checked arithmetic model and a successful assembly pilot.
  The release tests had 182 passes and three failures involving expected
  instructions or snapshots. The directory contains control data.
  The candidate runtime comparison and instruction proof are open.
* [Strided cursors](../strides) at `perf/proof-strides` (9a234bcaa)
  passed 145 lowering tests. A Clippy lifetime diagnostic and incomplete
  measurements remain. The stored baseline image is partial evidence.
* [Guarded division](../regions/guardedmul) and
  [path balancing](../regions/balancedmul) retain exploratory results
  on `perf/guarded-muldiv` and `perf/balanced-muldiv`. Full consumer
  and gas qualification are open. [Vault proofs](../vaultproof) are
  work in progress. Older short-view, equality and traversal pilots are
  also archived as experimental branches.
