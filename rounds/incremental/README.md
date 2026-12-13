# Incremental compilation and verified rewrites

Before measurement, hypothesis for the filesystem owner: separating override membership
from each open document's content will reduce file_content re-execution by 100× on
steady-state comment edits, without moving the work into a new per-file query. Check
aggregate Salsa re-execution, open/close, bulk replacement, disk fallback and diagnostics.
A first open or final close may still invalidate membership. Preserve the upstream
ls_reexec driver, ABBA order, one and four thread Scarb builds and all first-round cases.

For lowering, compare pure scalar reuse and elimination of widening followed by a
provably safe narrowing. Require an immutable SSA value, preserve failure cases and
linear effects, and test repeated computations inside loop bodies. Track VM steps,
range checks, gas, holes, and serialized size. Keep the original compiler's division
optimization in this candidate. Proving throughput is deferred. Re-run against
5972a12ede7ef3e197da187f10c5ff20ca47278b and isolate new rules with focused fixtures.

A separate scaling experiment tests a deliberately redundant generated arithmetic
tree. At 2,048 leaf products, cycle through 1, 16 or 2,048 distinct salts, then
alternate balanced sums and products to a single value. Expect the saving to
shrink as distinct work increases. Measure total VM steps and estimated gas,
check each final value against independent Python modular arithmetic, and retain
the no-sharing case. This tests the ceiling of CSE on synthetic expressions.

## Disposition

The fixed local screen passed. Two Scarb timings remain open for investigation.
The largest improvement in executed code came from high duplication. Warm diagnostic
latency stayed around 73 ms despite the reduction in query executions. Keep the changes
separate for upstream review. No upstream adoption or production qualification is implied.

* A is upstream Cairo 5972a12ede7ef3e197da187f10c5ff20ca47278b.
* B is the local Cairo fork at f8bc09b8fd32a6452fe9d41485df1f833f7223a9 on
  `perf/verified-incremental`. It includes the earlier division and Join work in
  fd1dc693e789bd136c11c3d5d8c9dedfca5fd194. Division and Scarb size improvements
  already appeared in [round one](../../receipts/README.md).
* Apple M4 Max, 14 logical cores, arm64 macOS 15.3.1. Rust 1.97.1 release,
  Scarb 5452a2aff80adeab1200ab3a5bc2d0c14a18f781 with Rust 1.100.0, Lean 4.36.0.
  Other builds were observed on the host. Treat timings as exploratory.
* [Same-build control](control.json) · [Comparison one](one.json) · [Comparison two](two.json)
  · [Diagnostic and loop samples](supplement.json) · [Scaling samples](scale.json)
  · [Exported reduction](reduction.json)

### Generated code

One supplemental A, B, B, A series for each fixture. Each count includes the test
wrapper. Gas is the test runner estimate. It does not determine network fees.
The balanced tree has 2,048 leaves of the form (x + salt) × y with cycling salts.
The reduction alternates field addition and multiplication. The final assertion uses
an independent Python reference at x = 17, y = 23. The unique case controls for
unsound sharing and shows the lack of benefit without repeated expressions.

| Metric | A | B | B | A |
| --- | ---: | ---: | ---: | ---: |
| Tree, 1 distinct leaf, steps | 6,155 | 25 | 25 | 6,155 |
| Tree, 1 distinct leaf, gas | 615,400 | 2,400 | 2,400 | 615,400 |
| Tree, 16 distinct leaves, steps | 6,155 | 66 | 66 | 6,155 |
| Tree, 16 distinct leaves, gas | 615,400 | 6,500 | 6,500 | 615,400 |
| Tree, 2,048 distinct leaves, steps | 6,155 | 6,155 | 6,155 | 6,155 |
| Tree, 2,048 distinct leaves, gas | 615,400 | 615,400 | 615,400 | 615,400 |
| Widen and narrow, 256 iterations plus upper edge, steps | 7,469 | 5,927 | 5,927 | 7,469 |
| Same, gas | 1,032,000 | 628,510 | 628,510 | 1,032,000 |
| Same, range checks | 770 | 513 | 513 | 770 |
| Same, memory holes | 2,057 | 1 | 1 | 2,057 |
| Field reuse, 128 iterations plus edges, steps | 2,015 | 1,886 | 1,886 | 2,015 |
| Same, gas | 210,640 | 197,740 | 197,740 | 210,640 |
| Checked u8 acceptance and rejection, steps | 44 | 44 | 44 | 44 |

The 246.2× and 93.3× step reductions are synthetic limits of scalar sharing.
In the conversion loop, steps fell 20.6% and gas fell 39.1%. In the short field
loop, steps fell 6.4%. These changes simplify each iteration. They do not move
work across loop boundaries. No proving measurements were performed.

### Fixed suite

Both full comparisons returned the following deterministic counts.

| Metric | A | B | B | A |
| --- | ---: | ---: | ---: | ---: |
| Contract or plain comment, file_content executions per edit | 2,998 | 1 | 1 | 2,998 |
| Contract comment, total queries | 3,234 | 237 | 237 | 3,234 |
| Plain comment, total queries | 3,214 | 217 | 217 | 3,214 |
| Structural insertion, file_content executions per edit | 330 | 1 | 1 | 330 |
| Structural insertion at top, total queries | 2,713 | 2,384 | 2,384 | 2,713 |
| Structural insertion at end, total queries | 1,910 | 1,581 | 1,581 | 1,910 |
| BLAKE2s chain, steps | 3,167 | 3,167 | 3,167 | 3,167 |
| Transfer batch, steps | 6,009 | 6,009 | 6,009 | 6,009 |
| Division chain, steps | 9,240 | 8,728 | 8,728 | 9,240 |
| Scarb edited CASM bytes, one and four threads | 9,484 | 9,441 | 9,441 | 9,484 |

Hash and transfer Sierra text changed across arms while CASM was identical.
Scarb clean and edited rebuilds agreed within each arm. No compiler or Scarb
wall-time gain cleared the repeated control screen. These signals appeared only
in the first comparison. A follow-up needs an idle machine and longer runs.

| Wall time in ms | A | B | B | A |
| --- | ---: | ---: | ---: | ---: |
| Scarb one thread clean edit, first | 444.5 | 482.5 | 478.8 | 448.2 |
| Same, second | 460.5 | 469.1 | 458.2 | 523.1 |
| Scarb four threads repeat, first | 45.8 | 51.8 | 48.1 | 45.7 |
| Same, second | 42.7 | 46.0 | 43.5 | 64.7 |
| Warm contract comment, median | 73.128 | 72.641 | 73.284 | 73.318 |
| Warm plain comment, median | 72.930 | 73.195 | 72.968 | 73.208 |

The last two rows come from the supplemental driver, one Rayon thread and 64 edits
per file per arm occurrence. Each timer covers override and full diagnostic collection.
Fresh-database error text and locations had to agree after introducing an unresolved
symbol. Closing the buffer had to restore the initial diagnostics. The next latency
experiment should separate validation of cached dependencies, untracked disk reads
and diagnostic traversal. Counts alone cannot establish which dominates.

## Implementation and assurance

1. `7ce1b01ec` changes cairo-lang-filesystem/src/db.rs. Salsa tracks each open
   buffer independently. Changes in membership and bulk replacement still invalidate
   the shared map. Salsa retains input handles over the database lifetime, so
   long-session churn needs a memory benchmark. Closing clears the slot and preserves
   disk fallback. Direct construction and bulk access are covered by compatibility
   methods. External users of the generated builder and durability API need review.
2. `48f749893` changes lowering's const_folding.rs. Follow lossless unsigned
   widenings to an SSA operand. Replace the checked conversion with an upcast only
   when the entire source range fits the target. Preserve unknown and failing paths.
3. `f8bc09b8f` changes lowering's config.rs, cse.rs and strategy.rs. Intersect the
   motion policy with resolved core felt252 add and multiply identities. Only
   copyable results and droppable inputs qualify. Exclude coupon and specialization
   base calls. Compact blocks in one pass. This is a conservative starting point
   for effect analysis. General interprocedural effects remain open.

[Optimizer.lean](Optimizer.lean) proves semantic preservation for a pure expression
optimizer, including rejection, state-dependent repetition for arbitrary iteration
counts, and reuse of an immutable value across an intervening effect. It proves
nonincrease under any nonnegative static weighting of checks, additions and
multiplications. [Sharing.lean](Sharing.lean) proves equality and exact expression
counts for a repeated pure subtree at any depth. With a two-operation leaf and
eleven levels, 6,143 arithmetic operations reduce to 13.

[translate.py](translate.py) generates ten contained-width pairs among u8, u16,
u32 and u64 via u128, plus five other nested field expressions. Lean checks
the assembly spelling against a decoded instruction list and proves the result
for all valid inputs. Removing ret, changing an AP operand and changing a
multiplication to addition each fail the semantic check. [reduction.py](reduction.py)
separately exports the one-salt function without the test wrapper and checks its
13 pushes and return against the expanded tree for every pair of field elements.

The trusted correspondence includes the source generator, specification, ABI,
immediate-add rule and semantics for a small subset of straight-line CASM. The
Rust implementation, SSA dominance, compiler pipeline, full VM, gas and other
programs are outside the proofs. The 16-salt and distinct trees have execution
checks only. Proof-aware decisions here use resource counts. A calibrated
instruction selection policy and loop-invariant code motion remain future work.

## Reproduce

From the challenge root, replay the fixed screen and check the saved supplementary
inputs, compiler identities, deterministic counts and Lean proofs. The latter can
run without rebuilding the compiler.

```sh
python3 challenge.py qualify rounds/incremental/{control,one,two}.json
python3 rounds/incremental/review.py
python3 -m unittest discover -s tests
```

For new measurements use a clean workspace set up from the local fork as in the
[quick start](../../README.md), passing revision f8bc09b8fd32a6452fe9d41485df1f833f7223a9.
Use fresh output paths. Keep scale.json and the exported function check together.

```sh
python3 challenge.py bench --candidate workspace/base --out results/control.json
python3 challenge.py bench --out results/one.json
python3 challenge.py bench --out results/two.json
python3 challenge.py qualify results/{control,one,two}.json
python3 rounds/incremental/check.py results/supplement.json
python3 rounds/incremental/scale.py results/scale.json
python3 rounds/incremental/reduction.py results/reduction.json
python3 challenge.py capture --compiler-only --out results/candidate.patch
git -C workspace/base apply --check ../../results/candidate.patch
```

The compiler-only capture including earlier division work replays to tree
`3828a987d7b5b7fee5f9daa79a164d57f1a93b37` with patch SHA-256
`1302312eae75da617652379737f4e2bf22251011b58526935b4dcd50684c5cb8`.
The three new commits alone also apply to the pin. That isolated configuration
has not been benchmarked. For rollback revert the three in reverse order.

Compiler checks from workspace/candidate passed with 208 release tests and 738
corelib tests (three ignored). On this machine Clippy used Homebrew OpenSSL and
LC_ALL=C to avoid a vendored build locale issue.

```sh
./scripts/rust_fmt.sh
LC_ALL=C OPENSSL_NO_VENDOR=1 OPENSSL_DIR=/opt/homebrew/opt/openssl@3 ./scripts/clippy.sh
cargo test --locked --release -p cairo-lang-filesystem -p cairo-lang-lowering -p cairo-lang-parser -p tests --lib --test e2e_test
target/release/cairo-test corelib
```
