# Guarded conditional reductions after decoding

Hypothesis before implementation. On f3df15a2ff3891e0e3b3cb13fd2ae4d14e76c875
the generated loop for ordinary records has two recursive transfers.
One carries a subtotal unchanged and the other performs a checked widening
addition of a parsed unsigned amount. Existing opt-in reductions cannot
represent this control flow. Seek lower per-record execution and verification
costs by sharing a checked entry guard and carrying a field subtotal over
both back edges, restoring the original type at the only successful exit.

Require a proof against wrap of every prefix, with no trust in array
length metadata or the prover's hints. Reject unknown provenance, effects
and changed cursor paths. On insufficient headroom keep the checked
arithmetic and exact panic ordering including malformed or short records.
Retain the scalar policy, default-off budget and explicit withdrawals.
No changes to the benchmark judge, Cairo sources, Sierra or VM semantics.

Compare direct ABBA (positive budget on each side), repeat and A/A, plus
default-off controls. Measure the original three-field records and
independent inputs including malformed, overflow, threshold, sparse flags,
short, mixed and adversarial cases. Report VM steps, holes, range checks,
gas and code expansion. Check emitted Sierra and CASM and prove the
arithmetic obligations independently. Reject pilots with delayed errors,
disproportionate growth or lost guards. Grouped reads are a separate
optional experiment.

## Candidate and evidence

Compiler 859c544e7ce899225097680c77f28b95c893277e. The default setting
is unchanged. A positive stack-loop budget can now handle two direct
tail sites after a sequence of checked unsigned fields and a felt flag.
Exactly one checked field must survive to the condition, widen, and feed
the checked add. The other branch carries the accumulator unchanged.
Both transfer the identical advanced cursor. No accounting for arbitrary
helper effects, accumulating more than once, non-widening or signed
operations, other input layouts or observation of partial totals is
attempted. Unknown shapes fall back. The shared headroom helper uses
the raw span length, so the guard is deliberately conservative.

The fast path carries the exact natural subtotal in felt252. On admission,
the modular distance fits u64 and the sum of the initial subtotal and one
maximum contribution per input cell fits the output type. Every nonempty
attempt consumes at least one cell. A whole record can contribute only
once. All prefixes therefore fit. On either failed guard the original
checked decoder, addition and overflow panic remain, with tail calls
converted to stack jumps. Every back edge restarts at withdrawal. The
target-specific runnable check and per-function size budget must both
accept the candidate. There is no grouping of reads or gas withdrawals.

### Direct measurements

Apple M4 Max 14 cores, macOS 15.3.1, Rust 1.97.1. Paired release ABBA
with one Rayon worker and 256 additional Sierra statements allowed per
function in both arms. The independent set was repeated byte-identically
and passed A/A, zero and 16-statement controls. All four independent
negative controls had unchanged counters. This is a research policy for
long reductions. **Keep it opt-in.**

| Workload | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| Language records, 96 | 3,819 → 3,598 | 529 → 485 | 418,830 → 394,690 |
| Independent all enabled, 96 u64 → u128 | 3,969 → 3,601 | 577 → 485 | 437,190 → 394,990 |
| Independent mixed, 96 u64 → u128 | 3,841 → 3,602 | 534 → 485 | 421,380 → 395,090 |
| Independent all disabled, 96 u64 → u128 | 3,679 → 3,599 | 481 → 485 | 401,470 → 394,790 |
| Independent empty u64 → u128 | 41 → 57 | 1 → 5 | 4,070 → 6,990 |
| Overflow before malformed u64 → u128 | 82 → 104 | 6 → 11 | 9,490 → 12,040 |

Of 172 boundary-heavy tests 84 improve steps, 84 regress and 4 are
unchanged. Gas improves in 82 and regresses in 86. Range checks decrease
in 48 and increase in 120. Holes are unchanged. Cases cover four width
pairs, lengths through 96, refusal just over the bound, exact final
headroom, noncanonical flags, failed typed conversions, truncated records,
skipped terms, and both orders of competing errors. Prefix failures are
checked against the exact expected panic. The worst increases were 22
steps and 3,090 estimated gas. The independent program grows from 78,675
to 79,311 Sierra statements. The standalone u64 → u128 function program
grows from 223 to 478 CASM words at budgets 0 and 256 in the same candidate.
The other three programs grow from 226 to 479 words each.

Only seven language cases change. Five improve steps, two regress.
The truncated record rises from 111 to 127 steps, and one enabled record
from 82 to 96. Eight records save a step but increase gas by 940.
The language program grows from 22,890 to 23,154 Sierra statements.
All 87 Starknet cases keep the same counters. All 738 active core tests
retain their counters, with three ignored upstream. No claim about compile
latency, billed fees or proving cost. As for the existing policy, assume
sufficient gas, no observations of the gas balance and no requirement to
preserve program hashes or exact out-of-gas thresholds.

### Assurance boundary

Filtered.lean reuses sumproof's arithmetic and untrusted witness
obligations. The theorem covers every list of checked contributions,
inactive flags and malformed records with the stated progress and
bounds, preserving the failure index. This is a model of the decoded
stream. The recognizer, compiler, ABI, decoder and VM remain trusted.

validate.py separately checks 187 selected instructions in the candidate
u64 → u128 standalone CASM. It matches field limits, both admission checks,
the original checked fallback and the final typed conversion. It emits
Lean replay obligations for the four actual back edges, conditional on
the symbolic stack at the flag and successful checked add. The checks
include stack order, refund, RC increment, cursor advance, subtotal
source and jump target. Of 1,837 single-token disassembly mutations each
was rejected structurally or changed the generated proof obligation.
Only the original obligations are compiled. Hints, failures outside the
selected intervals and the whole binary are outside this replay.

### Reproduction

Use clean compiler worktrees workspace/elisionrun/decoding and
workspace/elisionrun/conditional. Run the candidate checks there

```sh
./scripts/rust_fmt.sh
./scripts/clippy.sh -p cairo-lang-compiler -p cairo-lang-sierra-generator
cargo test --release --locked -p cairo-lang-compiler -p cairo-lang-sierra-generator --lib
```

From the challenge root, link the release drivers in their respective
checkouts. Use fresh output names for the counter reports. The reviewed
local binaries are pinned by digest. Independently linked tools can
have different hashes. For portable replay omit --rebuild. Lean 4.36.0
and Python assertions are required.

```sh
root=workspace/elisionrun
mkdir -p "$root/c"
python3 rounds/flow/link.py "$root/decoding" "$root/c/before" "$PWD/rounds/tail/execute.rs"
python3 rounds/flow/link.py "$root/conditional" "$root/c/after" "$PWD/rounds/tail/execute.rs"
python3 rounds/flow/link.py "$root/conditional" "$root/c/frontend" "$PWD/rounds/tailproof/frontend.rs"
out=$(mktemp -d)
for kind in control filtered default small broad core
do
    python3 rounds/conditional/cases.py "$out/$kind.json" "$kind"
done
python3 rounds/conditional/cases.py "$out/repeat.json" filtered
python3 rounds/conditional/review.py --rebuild
```
