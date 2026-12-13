# Share total multi-result computations

Before measuring, compare against indexguards (674e76b40). Ordinary Cairo
often uses both x / y and x % y, or more than one of &, ^ and |. A single
Sierra operation produces the entire result vector in each family. Reuse
the vector on paths where every reaching execution already computed it.
Expect fewer range checks and bitwise builtin uses, especially in unpacking,
integer encoding and bit manipulation. Also measure shifts in stack
pressure, holes, control flow, size and application counters.

Only recognized, total, deterministic core operations before implicit
lowering. Preserve nonzero checks, panic payloads, output order and exact
generic function identity. No sharing of U128MulGuarantee, linear values,
calls with coupons or arbitrary externs. Swap arguments only for bitwise
operations proven symmetric. Do not duplicate or speculate work. Require
equal SSA inputs after local substitutions, typed copyable outputs and
droppable inputs. Exercise signed and wide negative controls, mismatched
operands, effects, repeated uses, branch dominance, joins and zero. Check
the 59 language examples, 87 Starknet tests and 738 core tests. Compare
ABBA on release binaries and verify a second run with independent oracles.

## Measurement

Compiler `fbf9cda8207660f167c57b81429b8d4ded5a5fe5` on perf/reuse-outputs.
The patch under results/outputs.mbox applied on 674e76b40 to the same
tree. Formatting, Clippy and 91 release lowering tests passed. Three
snapshots cover ordered divmod, commuted bitwise triples and distinct
inputs. This changes the CSE stage, with no changes to corelib, Sierra,
CASM or the gas schedule.

Apple M4 Max, 14 logical cores, macOS 15.3.1, Rust 1.97.1, one Rayon
thread. Two release ABBA runs matched for each of the generated,
language and signature suites. The 22 focused tests include a same-build
control. Seventeen improved. Each integer width from u8 through u128
used 6 bitwise invocations in place of 18 across six pairs of inputs.
The same six nonzero divisions used 18 range checks in place of 36
(24 instead of 48 at u128). No changes for mixed operands, failing
zero division, signed division, dynamic / and % with separate guards,
or wide division with linear guarantees.

| Workload | Steps A → B | Estimated gas A → B | Range checks A → B |
| --- | ---: | ---: | ---: |
| Unpack 96 words | 4,926 → 3,774 | 599,880 → 444,360 | 1,534 → 958 |
| Six u32 divmod pairs | 168 → 126 | 19,220 → 13,760 | 36 → 18 |
| Six u128 divmod pairs | 210 → 147 | 24,860 → 16,580 | 48 → 24 |

The three nonempty unpacking examples improved by 12 steps and six
range checks per word. Nine of 738 core tests improved, including all
six unsigned operator tests. The 87 Starknet tests were unchanged.
No observed counter increases in these suites. The account applications
show a tradeoff. BLAKE2s validation used 1,448 fewer steps and 744 fewer
range checks but 782 more holes. SHA-256 validation saved 212 steps and
208 range checks with 82 more holes. BLAKE2s gained 14 Sierra words
while losing 81 CASM words. SHA-256 lost four Sierra and 168 CASM words.
The ABI and selectors matched. Costs are local runner observations.

[Reuse.lean](Reuse.lean) proves commutativity of the complete ordered
bitwise triple and the division identity, and models a dominating
computation used across effects, assuming immutable value semantics.
The Rust analysis and general backend are outside this proof.

## Replay

Use the [language setup](../language/README.md) and release drivers.
```sh
python3 rounds/outputs/review.py
out=$(mktemp -d "$PWD/results/outputs.XXXXXX")
for tree in indexguards outputs; do
    for tool in classes signature; do
        python3 rounds/flow/link.py workspace/$tree workspace/$tree-$tool $tool.rs
    done
done
for pair in control:indexguards fixtures:outputs again:outputs; do
    python3 rounds/outputs/fixtures.py "$out/${pair%:*}.json" --baseline indexguards --candidate "${pair#*:}"
done
for p in one two; do
    python3 rounds/language/examples.py "$out/$p.json" --baseline indexguards --candidate outputs --application
done
for p in first second; do
    python3 rounds/flow/signature.py "$out/$p.json" --baseline indexguards --candidate outputs
done
python3 rounds/global/compile.py "$out/classes.json" --baseline indexguards --candidate outputs
python3 rounds/flow/core.py "$out/core.json" --baseline indexguards --candidate outputs
```
