# Meter-dependent code and artifact selection

Pre-selector scope. A controlled probe exposed a successful return-value
difference under a fixed gas allowance. Test a program-level reference
artifact policy using existing compiler binaries only. Use deployed-class
data and indirect call edges, ignore debug names, and pin both source
and baseline artifact independently of the candidate. Preserve real
early and late outcomes, the allowed reserve case, disallowed direct
getter classes, a control without observable reserve, and deliberate
mutations. Compare optional successful-result assumptions with exact
artifact replay. Keep schema reader inlining outside the selected build.

## Decision for Cairo users

Keep the reference artifact when behavior depends on a gas read, a reserve
succeeding, an explicit withdrawal, a tight limit, or an external observer.
Include callers and callees in that decision. Matching the class alone
cannot freeze a changed caller's gas budget. For exact replay also pin
the CASM backend, class dependencies, initial state, caller, runtime,
tariff and input budget. Disabling gas changes the program.

For ordinary programs under sufficient gas, compare values, panic
payloads, effects and ABI separately from cost. That comparison assumes
the code and its callers do not make decisions based on resource usage.
Even two successful executions can return different values without an
out-of-gas panic. A cheaper program can cross an explicit gas threshold.

The primary reproducible pair compares two adjacent compiler revisions
that both precede the held experiment. The second pair reproduces the
same issue in the held experiment. This is a general cost-model boundary.

| Arm | Compiler revision | Role |
| --- | --- | --- |
| M | `887a6b9a7754def709d4648ef0759691272f92bf` | adjacent casts |
| N | `e7cdd95e74e0a938e307aa14aace31d69890d495` | interleaved casts |
| O | `4532157416b1fed9869670589f347c314583d12b` | unrestricted schema reader, held |

The reference is **artifacts/threshold-M.json**, SHA-256
`16b3612c10521344a3392fd0c286fbc46d15e8b350572e8d7f7a14082e25c2c5`.
The corresponding N digest is
`4cc51f1a854b55b69853d27a12d6e8ccbca9d37043315e35de2ff7ccc26b4271`.
These are hashes of the complete CLI output bytes, including debug
metadata. They differ from Starknet class hashes. All 12 class files
are pinned in reference-pins.json. The check script separately pins
that manifest, the fixture and release tool receipts, and mirror results.

## Observed outcomes

A library dispatcher calls the generated contract wrapper once, parses
`[7, 8, 9]`, then calls a sibling helper that tries to reserve the requested
gas. Success immediately returns the gas and yields quantity nine.
Failure yields zero. The test allowance is 1,000,000 in every row.

| Parser | Compilers | Reserve 900,000 | Discriminating request | Reserve 920,000 |
| --- | --- | ---: | ---: | ---: |
| Explicit fields | M → N | 9 → 9 | 914,000 gives **0 → 9** | 0 → 0 |
| Derived Serde | N → O | 9 → 9 | 913,000 gives **0 → 9** | 0 → 0 |

`observe` expects zero. The updated compiler fails that expectation
with the payload nine. The mirror reverses the expectation and confirms
normal completion on the updated compiler and a zero payload on the
reference. `value` also captures the returned quantity directly. The
intentional assertion failures are required negative evidence. A
terminal parser and even a separate observer function leave the issue
intact. A local check for a later read within the optimized function
cannot cover this case.

The ordinary control returns nine on both M and N. Its successful
dispatcher test changes from 214 to 206 steps, 22 to 19 range checks
and 84,040 to 83,500 estimated gas, with 2 to 7 memory holes. No claim
of overall speedup follows from the failing assertion paths. Probes
are interleaved ABBA on an Apple M4 Max, macOS 15.3.1, single Rayon
thread. Receipts store one copy of equal repeats. These are
`cairo-test --starknet` library calls and separately compiled, default
allowlist-accepted Sierra classes. The tests do not execute the saved
class JSON directly. No mainnet deployment or proving measurement.

## Gas contracts and existing optimizations

* `corelib/src/testing.cairo` documents exact available gas consumption
  immediately before a withdrawal. At that boundary the non-inlined
  observer in read.cairo sees `0xed9ea` → `0xedc06` on M → N.
  The separate unspent-gas test, including the local wallet, sees
  `0xede9a` → `0xee0b6`. Both deltas are 540. The original observation
  in observation.cairo sees 974,510 → 977,550 on N → O outside that
  boundary. Treat it as a returned value only.
* `crates/cairo-lang-sierra-to-casm/src/invocations/gas.rs` dispatches
  the available-gas read to a duplicate and the unspent-gas read to a
  wallet-aware builder. Their cost cases differ in
  `cairo-lang-sierra-gas/src/core_libfunc_cost_base.rs`. The default
  Starknet class allowlist rejects both getter libfuncs on all three
  compilers. That rule alone cannot exclude observers.
* `corelib/src/gas.cairo` explicitly returns an option from reserve
  creation based on the counter. Those libfuncs pass the default class
  allowlist. Generated entry and dispatcher code already includes
  withdrawals in `cairo-lang-starknet/src/plugin/{entry_point,dispatcher}.rs`.
  Rejecting every withdrawal would also discard the ordinary candidate.

## What a global opt-out can do

`selector.select` defaults to exact reference bytes. A wrong reference
pin stops selection. An untrusted candidate falls back. Only literal
`allow_cost_change=True` tries the optional research guard. It requires
matching ABI, class format and endpoint selectors. Its independent
Sierra reader decompresses the pinned format, starts from **all** entry
indices and walks every branch and user function edge in both classes.
No control decision uses a debug name. Unsupported operations,
syscalls and observers force reference selection. The measured prologue
withdrawal and redeposits are tolerated only under the sufficient-gas
assumption. The optional guard accepts only the ordinary pair here.
Its uncalled getter and unrelated pure function named like a reserve
are intentional controls.

The selector is a demonstrator over trusted compiler outputs. It neither
validates arbitrary Sierra nor proves that the candidate is equivalent.
Static tests cover direct reserve, indirect reserve, a second endpoint
calling the observer, and a separate explicit withdrawal. Mutations
exercise one-sided observers, unknown operations, external calls,
incompatible interfaces, bad pins, malformed input and misleading debug
metadata. Synthetic cases are parser tests only.

A compiler implementation could use a whole-root decision before
optimization warm-up, or compare two isolated compiler products as here.
The pre-optimization walk in `cairo-lang-lowering/src/db.rs` should use
`lowered_direct_callees` with `DependencyType::Call` across concrete
functions and external match arms, a visited set for cycles and exact
extern identities. Include cost edges for coupon dependencies. Cost
edges alone skip paid calls and withdrawal success arms. Preserve
generated-prologue provenance or fall back conservatively. Unknown
external dependencies require a caller-supplied closure or exact replay.

Install any profile under mutable database access before queries, and
reacquire IDs as in `cairo-lang-starknet/src/compile/size.rs`. The
compiler facade, test plugin and Starknet compiler have distinct entry
paths. A facade-only check misses the others. A read-only final Sierra
query is too late to change the optimization inputs safely. Turning off
one pass, disabling all optimizations, or keeping loop metering fixed
does not recreate earlier gas consumption. A resource-dependent user
needs a specified reference product and environment. This experiment
does not change compiler defaults or authorize integrating O.

## Replay

From this directory, with Python 3.14 and no optimization flags:

```sh
python3 check.py
# With existing pinned release binaries under workspace/elisionrun
python3 capture.py
python3 mirror.py | cmp - mirror.jsonl
```

The offline check uses only the standard library and saved evidence.
The second command checks the three source pins and CLI hashes, repeats
20 fixture runs and 24 class compilations, checks the six rejected
getters and requires byte-identical reference and trial outputs on
repeat. The mirror adds eight fixture runs. No compiler rebuild is needed.
`capture.py --record` is only for an empty evidence directory.
