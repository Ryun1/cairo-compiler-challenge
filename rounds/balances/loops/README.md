# Avoiding joins just before a tail call

The shared 96-item batch transfer with narrow debits already performs
its high-limb update only on borrow or carry. Starting from compiler
e30c07e3c3ed2030d4c8e56f7342ac3b55a16166, investigate the overhead of a
control-flow join just before a recursive tail call when the two arms
feed only constructed scalar state. The hypothesis is that duplicating
one small tail under each incoming edge can skip alignment and data
copies. Preserve both branches, every gas withdrawal and all observable
effects. Do not change stack conventions, contract code, storage or the
semantics of checked updates. Require paired ABBA numbers, A/A, adverse
resource reporting, a measured code size bound and Lean reasoning. Stop
or change approach if the broader suite regresses or growth dominates.

## Result

Compiler `dfe79e0400a8cb6c2f32cea0ff60bbcca09104c5` replayed cleanly
over the baseline above to tree `52b7ec7335a330f7bb00cdf4f84b6b9653b6831f`.
A loop may have a single self-call that just packs two fields of a
structure and returns every result in order. When exactly two gotos
feed both fields and at least four typed variables into this block,
the compiler can clone the tail into one predecessor. The normal
block pass merges the other. This avoids paying to align and copy
values at the join immediately before pushing them as arguments.
The call must use at most eight estimated words. The existing limit
of 20 blocks and 64 statements remains. Storage loop unrolling is
unchanged. Calls using coupons and specialization base calls are excluded.

Scoped formatting, Clippy and 107 release library tests passed. Release
measurements used Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust
1.97.1, Lean 4.36.0 and one Rayon thread. A/A agreed exactly. Repeated
ABBA runs matched for both 44 focused cases and the 59 language and 87
Starknet tests. There was also a separate ABBA with 49 pricing cases.

| Incremental gain from splitting tails | VM steps | Memory holes | Estimated gas |
| --- | ---: | ---: | ---: |
| Shared 8-item transfer | 336 → 300 | 21 → 9 | 35,380 → 31,660 |
| Shared 32-item transfer | 1,200 → 1,020 | 93 → 33 | 127,540 → 108,940 |
| Shared 96-item transfer | 3,504 → 2,940 | 285 → 97 | 373,300 → 315,020 |
| 96 random u128 debits and credits | 3,663 → 3,181 | 149 → 51 | 387,910 → 338,730 |
| Invoice with 96 price × quantity lines | 3,393 → 2,829 | 190 → 2 | 374,690 → 316,410 |

All 30 nonempty transfers with u32, u64 or u128 inputs improved,
including exact panic expectations for debit, credit and failure
priority. Empty inputs and the 11 u256 controls were unchanged. Only
the three transfer lengths improved in the shared suite. Six pricing
cases improved in steps and gas, one additional failure case in gas
alone. No observed resource increases. Range checks stayed the same,
including all 288 in the shared 96-item transfer. No syscall changes.
Standalone batch CASM stayed at 439 words in both offset listings.

### Cumulative across five passes

Two additional ABBA comparisons from compiler
`fbf9cda8207660f167c57b81429b8d4ded5a5fe5` through the candidate cover
the 49 cases from `rounds/elision/products`. These include the earlier
division and product results. Use one comparison for a given workload.

| 96-item pricing workload | VM steps | Memory holes | Range checks | Estimated gas |
| --- | ---: | ---: | ---: | ---: |
| Fixed scale | 8,280 → 2,445 | 286 → 2 | 1,727 → 480 | 961,240 → 278,010 |
| Variable ratio | 8,568 → 3,309 | 286 → 2 | 1,727 → 576 | 999,640 → 371,130 |
| Invoice | 17,784 → 2,829 | 382 → 2 | 4,511 → 480 | 2,116,120 → 316,410 |

39 of 49 cases used fewer steps. The 40-operation chained division
case still increased memory holes from 1 to 81 as reported in the
earlier division round. No other counter increased. These are local
runner measurements, including setup and assertions. They say nothing
directly about proof generation time, fees or network throughput.

### Assurance boundary

The Lean argument substitution proof models simultaneous remapping of
packed fields and arbitrary live-ins. It lifts to every finite loop
prefix under the same branch behavior and abstract gas operations.
`decode.py` separately extracts both successful outgoing paths in the
emitted CASM, following the unconditional jumps to the tail call and
requiring immediate return. Lean evaluates those records with symbolic
input slots. It checks the next RC pointer, gas refund, span cursor,
end pointer, both updated u256 values and target PC for all four
paths. The decoder and record comparison rejected 217 mutations to the
copy instructions and transfers of control. Offset listings are pinned
and exactly reproducible. This does not certify the Rust matcher, the
decoder, frame assumptions, preceding limb code, panic internals,
or whole compiler.

The final unspecialized loop withdraws 3,510 instead of 3,910. With
sufficient original gas the next call gets 620 more gas on a plain
credit, or 400 more on carry. The resulting gas difference
can be observed by a caller with tight gas bounds or explicit gas
introspection. No gas opcode or cost schedule changed.

## Reproduction

Use clean release builds at `workspace/outputs`,
`workspace/elisionrun/balances` and `workspace/elisionrun/tails`.
Keep the files above and use new output paths.

```sh
p=rounds/balances/loops
a=elisionrun/balances
b=elisionrun/tails
python3 "$p/review.py" --rebuild
python3 "$p/examples.py" workspace/aa.json --baseline "$a" --candidate "$a"
python3 rounds/elision/products/bench_products.py workspace/pricing.json \
  --baseline "$a" --candidate "$b"
for n in first second; do
  python3 "$p/examples.py" workspace/transfer-"$n".json --baseline "$a" --candidate "$b"
  python3 rounds/language/examples.py workspace/language-"$n".json \
    --application --baseline "$a" --candidate "$b"
  python3 rounds/elision/products/bench_products.py workspace/overall-"$n".json \
    --baseline outputs --candidate "$b"
done
```
