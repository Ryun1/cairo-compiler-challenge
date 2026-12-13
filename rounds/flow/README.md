# Flow-sensitive optimization

[Consumer results and tradeoffs](RESULTS.md) · [Reproduction](REPLAY.md)

The experiment log below records the hypotheses in the order tested.

Compare the previous fork f8bc09b8fd32a6452fe9d41485df1f833f7223a9 and the
new branch on identical Cairo programs. Also keep the original upstream screen
unchanged. Test these hypotheses before ranking changes.

* Lowering should eliminate a checked cast at a join when every edge carries a
  lossless widening from an unsigned range inside the destination. Reject mixed
  or unproved edges. Measure steps, gas, range checks and holes.
* Reuse only total deterministic scalar expressions. Translate names across
  branches and require agreement on every predecessor. Preserve distinct operands,
  failure, calls and effects. Compare branch-heavy fee and balance arithmetic.
* Generated recursive loops can carry an invariant value from the caller when it
  replaces a parameter used exclusively by that operation. Test changing inputs,
  zero trips and early exits. Count entry costs and repeated work separately.
* Avoid invalidating unchanged documents and measure genuine edits separately.
  Preserve external disk changes and diagnostics after close or replacement.

Keep raw unsuccessful results. Use local release builds, serial ABBA and explicit
semantic assertions. Distinguish synthetic kernels from the existing consumer,
and separate all timing from deterministic execution counters. No proving.

## Incremental experiment

The first pilot populated stable overrides **after** the initial diagnostic pass
(see late.rs). That gave little change. The second experiment loads the same
explicit dependency snapshot before first analysis (edit.rs) so Salsa can
observe its actual durability from the beginning. Check both versions against
fresh errors, a transition back to disk, and separately timed disk-only edits.
No disk-only speedup is assumed.

## Ordinary application and policy search

Compare the previous fork with this round on the complete pinned cairo_level_tests
project, including ERC20 transfer, event, storage, deployment and dispatcher tests.
Keep default compiler behavior as the control. Separately vary the public
InlineSmallFunctions threshold to search for policy choices that improve execution
while preserving all tests. Reject any increase in steps, holes, gas or reported
builtin use on a per-test basis for automatic selection. Report Sierra statement
counts separately. Preserve all measurements, including rejected thresholds.
An experimental winner requires separate clean compiler measurements and review
before changing the default. Also generate independently checked branch-and-loop
cases across input widths, mutable paths and distinct operations.

## Second loop experiment

The initial loop pass hoists one computation. In a separate checkout, try a
straight-line chain whose intermediate values have no escaping uses. Never
duplicate a shared intermediate and never import a varying operand. Preserve
operand order, exit paths and ordered effects. Count the one-time work for
zero-trip loops. Compare with the initial pass as well as the previous fork.
Retain an independent measurement of fixed-suite behavior.

## Dependency validation

Evaluate a client that reloads a project snapshot from disk per edit, with the
active edit overlaid in memory. Compare rebuilding every override slot on
385c69631 with validating the same bytes against the existing per-file inputs.
Use sorted paths, compare contents (including same-length changes), preserve
removal and order semantics and exercise a missing dependency and recovery.
Keep directory enumeration, file reads, submission and diagnostics inside
the clock. Separately measure a caller that already has source buffers.
Verify against a fresh database including semantic changes across files.
Do not cache disk content in clients that have not opted in.

## Mixed representations and richer effects

Compare a further fork with 385c69631 on multiple compact widths, literal
sentinels at the inclusive bound and its successor, nested selection and
escaping intermediate values. Extend expression reuse to explicitly resolved
wide products and division by a typed nonzero value. Treat those as eligible
for reuse only. Their argument types differ from their result types, so they
cannot blindly occupy loop parameter slots. Reject any changed results, test
failures or syscall counts. Keep unmodified application counters alongside
these cases. Check the costs of empty batches and cold paths separately.

### Stress protocol

Independently generate exact reference results in Python for nested narrowing
with mixed widths and literal boundaries, repeated products and quotients,
and ordered loop chains. Include zero, one, early return, continue, changing
tail and escaping-intermediate branches. Test the same generated sources on
the previous fork, single-operation fork, experimental chain fork and typed
join fork, reversing execution order on alternate seeds. Stop at first failure
and retain source, stderr and any completed rows. Track regressions per test,
even for a variant that is faster in aggregate. Timing is out of scope here.

## Repeated guards

Measure the typed join version against a variant that reuses a previous
deterministic branch on the same lowered values when its selected arm
dominates the second check. Test both success and failure, an escaping
proof value and a join that invalidates the fact. Use the exact resolved core
function identity including type arguments. Restrict to scalar equality,
nonzero tests and checked conversions. Preserve calls, syscalls, panic
conditions and the order of effects. Compare ordinary application and core
library tests as well as new probes. Keep a separate comparison of
same-operand arithmetic identities if they change existing snapshots.

## Sierra stack tracking

The current generator recomputes the maximum of the whole known stack after
each libfunc. Previously stored indices are strictly below the prior offset.
Only output IDs can now have indices above it. Read their final associations,
including overwritten IDs and removals. Preserve the old offset as a floor.
Check the full scan in debug builds and compare with a separate test oracle.

Compare 1749f3617 with the new version. Time the exact known-stack update
in a growing sequence of outputs, and separately time complete compilation
of generated straight-line Cairo, a fixed hash program, and the pinned
application test project. Use ABBA and distinguish microseconds per sequence
from whole compiler latency. Require byte-identical Sierra, check the model
in Lean, and retain both wins and losses. No execution or gas gain expected.

## Demand-driven match analysis

Profiling the pinned test project suggested allocation and equality-analysis
overhead. In the match optimizer, a fix needs an enum match and either a
matching enum construction or an earlier match that established the variant.
Try screening impossible cases before constructing equality and backward
demand state. Compute visibility only on the first fold that needs it.
Compare with 1681c63fb on the full project, straight-line code, the pinned
hash and cold compilation including CLI startup. Require identical Sierra.
Exercise the omitted path against the existing analyzer in unit tests.

## Equality intersections

Each join collects variables from maps of equalities, relations and their
reverse indexes. Many references repeat. Test a version that visits each
distinct variable in first-seen order, borrows fields while finding aggregate
intersections, and avoids per-relation heap iterators. Retain the minimum
variable ID as the canonical representative and compare the partition against
the original repeated-members algorithm in unit tests. Never assume identical
values across paths that disagree. Use the same 12-cycle protocol against
7b828f330. Check byte-identical Sierra before considering CPU or wall time.

## Diagnostic dependencies

Sampling the 215-file managed edit workload identified validation of
module_all_used_uses during the unused-import pass. Avoid that recursive
query for a module with no non-public import candidate. For every eligible
import still consult all descendant uses, preserving diagnostic order and
resolution-error behavior. Compare against 78041d1f1 with identical
in-memory contract edits and cross-file changes. Verify exact warning/error
text on imports used only in a descendant, unused imports and public exports.
Test the disk path separately. Expect some work to shift to other queries.

## Refinement across different checked widths

Extend exact guard reuse on top of 78041d1f1. A successful narrower unsigned
cast proves that a wider target accepts the value. Its typed witness can be
upcast. A failed wider cast proves that a narrower one also fails. Require
the identical SSA input, unsigned native integer bounds, an ordinary checked
conversion and dominance of the specific arm. Preserve the checks in the
other directions, at a rejoin or for a different input. Test both endpoints,
success and failure chains, generated combinations and all ordinary suites.
Check resource regressions independently from the proof of value preservation.

## Cost of inlining decisions

Measure the default policy on the pinned application with the existing
estimator instrumented via the compiler API. Count invocations and the time
spent generating dummy Sierra and building CASM separately. Verify identical
emitted Sierra against the uninstrumented policy. Require exact size estimates
and identical policy decisions for any replacement. Profile before changing
the implementation, since cold compiler latency includes much more than CASM.

## CSE transport costs

Try transferring the available-expression table to the last arm of a match,
cloning only for the others. Keep argument order, SSA renaming and full join
intersection. Skip the rebuilding walk in the absence of substitutions.
Compare against 78041d1f1. Include workloads with many branch arms and live
expressions alongside the small programs and pinned application. Require
identical Sierra on every input and stable counters. Check the branch
and intersection laws separately and test against the old implementation.

Test storing a single result inline rather than as a heap-allocated
one-element vector, with a boxed slice fallback for every other arity.
Exercise the old all-boxed representation in the reference pass.

## Cumulative validation

Compare the previous fork against the full recommended line through
78041d1f1 and the CSE rewrite on the first 4096 seeds of stress.py. This
extends the first 2048 seeds and deliberately reuses them. Compare each
case, require stable syscall counts, and require identical counters for the
CSE implementation change. Keep the longer loop chains, mixed-width guards
and speculative import filtering outside the recommended line.

## Edit to Sierra

Measure full test-program compilation and diagnostics immediately after
changing the balance calculation in the pinned contract or a helper called
from that calculation. In the second series, change only a same-length
integer literal in another file. Use the same binary for bulk (A) and
per-input validated (B) snapshots and time disk reads through production
of the in-memory program. Compare serialized Sierra outside the timed
region, for every edit, with a fresh database. Require every edit to produce
a different program. Report the cost of fresh builds separately.

## Scope debug-name reuse to one emission

The debug ID pass recursively formats types and libfunc names at each
occurrence. Try memoizing the replacement for each numeric identifier
in its own namespace within DebugReplacer::apply. A cache must never
span databases or revisions. Other replacers may have stateful semantics
and should keep the original traversal. Compare the complete printed
output, since ordinary equality intentionally ignores debug names. Test
the project, independent fresh compilations on every edit, all small
programs, and nested generic and user types. Report both cold and warm
latency with debug IDs enabled. Do not infer a gain for stripped builds.

## Shared unsigned joins

A redundant check can survive when an intermediate balance is both returned
at its original width and checked against a smaller limit. On the line
through aa1ccf33d, try transporting only the narrow witness and widening it
at the start of the join for any other uses. Require all incoming proofs
and lossless reconstruction to an ordinary unsigned type. Preserve the
original ordering of every existing operation. Validate shared roots, nested
joins, early uses, unsigned boundaries, one unknown edge, a failing literal
and passing the value to other functions. Compare against the previous
unmodified compiler and retain all increases in any cost.

Compare the two successful incremental mechanisms together using one
direct comparison. Use full replacement plus the original debug printer
at 78041d1f1 versus validated snapshots plus the cached printer at
aa1ccf33d. Keep the original 12 contract and 12 dependency edits, measure
four ABBA cycles, and check all the emitted text against the independent
fresh-database series.

## Independent project check

Use the staking benchmark inputs and project template maintained in the
pinned Cairo checkout. Fetch only the three exact revisions before timing,
use clean checkouts and time single-thread compilation offline. Compare the
previous fork with the selected line including names, and separately
measure validated snapshot reloads on a real contract edit if feasible.
Track wall and CPU, emitted size and hash. Preserve any observed output
difference for inspection before attributing a performance benefit.

The staking smoke run had matching function and statement counts, and
different raw IDs. Record the original program hashes and compare the
result of Cairo's CanonicalReplacer, which renumbers declarations in order,
independently of timing. Require the full canonical text to match.

On the same pinned staking sources, vary only the ALPHA constant (25 to
37) in an in-memory override of constants.cairo. It is used in both the
reward supplier and staking code. Re-scan the contract, dependencies and
corelib on each edit. Compare full input replacement and validation in
aa1ccf33d through in-memory Sierra without the readable-ID pass. Exclude
serialization and canonicalization from timing. Verify every changed
program against a fresh database. Report if the helper change does not
appear in the generated code.

## Integrated comparison

Run the unchanged upstream challenge twice for 21f6122dc. Compare cold
compilation directly against f8bc09b8f, with identical Sierra required in
the application, hash, consumer and straight-line tests. Compare staking
separately as its printer uses raw IDs. The staking driver records internal
wall time only. Measure process CPU and wall including writing both raw and
canonical programs in a separate series. Keep the patch against the
upstream baseline and the incremental series against f8bc09b8f independent.

## Repeated key derivations on real transfers

On 21f6122dc the pinned ERC20 read-modify-write computes the two balance
addresses twice each. Extend CSE to resolved, deterministic core address
conversions and ordered Pedersen on identical SSA inputs, before lowering
implicit builtin pointers. Reuse a dominating result only. Do not move
syscalls, assume different owners are distinct, or cache storage contents.
An intervening write or external call can change the balance but cannot
change the key of an unchanged owner. Compare every step, hole, gas,
builtin and syscall count for all 87 tests, measure the 738 active core
tests and test nonzero transfers, fees, events, a self-transfer, changed
keys, reversed inputs, and a second read after a write. Treat the key
function as arbitrary and deterministic in the proof. Include the case
where an arm lacks the result, and never speculate a hash across a branch.

## Pairing loop iterations

Try reducing the cost of recursive loop calls in a separate experiment
off 21f6122dc. Copy the body once for a generated loop with a unique
direct self-call in tail position. Transfer the actual arguments in
order and require the exact same return variables, including implicit
builtin, system and gas values. Preserve each original withdrawal,
redeposit, exit and panic path. Do not speculate the next iteration.
Bound code growth to small bodies, measure total program size and short
loops, and require exact syscall counts. Test pinned contracts and
the complete core suite. Reject automatic adoption on any regression.

The broad pairing pilot changed serialization loop costs, failed the
fixed dispatcher gas assertion and increased several short paths. For
a second run, require a direct storage read or write in the loop. Verify
that the exact gas test now passes and capture any remaining regressions.

The first key pass changed costs in integer-indexed vector operations.
Try limiting reuse of the final base-address reduction to proven complete
paths. Prioritize discharging repeated hashes on address keys and preserve
standalone conversions where changing their lifetime may increase cost.
Keep the complete 92-case comparison and core suite for every attempt.

## Static path hashing

Evaluate the exact core Pedersen operation at compile time when both
arguments are integer constants of the resolved field type, using the
workspace's existing StarkHash implementation. Allow the existing base
address normalization to consume that result. Do not fold unknown inputs,
calls with coupons or other functions named pedersen. Use the same native
field conversion as the division pass including negative inputs. Verify
against residual runtime calls on nonconstant parameters with negative
and boundary field elements, then compare on storage trees, user
transfers, corelib and the other unmodified programs. Verify gas tests and
check for memory-hole regressions separately. This optimizes the concrete
upstream primitive only, with no assumption about other network hashes.

## Execution candidate

Compare the combined scoped address reuse, static hash evaluation and
storage-only loop pairing with f8bc09b8f and with 21f6122dc. Require every
test to retain its result, ordered event checks, storage effects and
syscall counts. Include CASM instruction words, holes and builtin counts.
Retain a second line without static folding if it adds holes. Treat a
reduction in gas with extra holes as a tradeoff. Also check against the
Jezero reference signature tests at 43eb5c4cd using both hash features,
where the expected result is no signature speedup. Never treat upstream
Pedersen optimizations as applicable to other primitives.

## Hash chains and loop boundaries

Test whether the same tail duplication applies to generated loops directly
using BLAKE2s or SHA-256. Keep the same calling convention, single tail,
and checked per-iteration effects. Permit up to 48 blocks and 160 statements
in a hash loop. Compare full Jezero account validation and negative vectors
in both modes. Measure Sierra size and require a material benefit on
validation before considering inclusion. Separately check the storage
candidate at zero, odd, even and maximum lengths and with early exit.
Measure the final candidate on the pinned staking sources, allowing CASM
to change but requiring each build to repeat deterministically.

## Fixed positive divisors

A safe unsigned divmod by a known positive divisor has a quotient bounded
by floor(MAX / d) and a remainder at most d - 1. Try emitting the existing
bounded_int_div_rem with a singleton NonZero divisor type and deriving the
result types exactly as Sierra does. Upcast for existing wide consumers,
reuse the tighter witnesses for checked narrowing. Exclude all other
functions, signed operands, dynamic divisors, coupons, specializations and
divisors requiring a different Sierra algorithm. Test boundary values and
the two original signature suites, corelib, payment and deployed applications.
Report code growth and all regressions. Keep the change separate unless
the broader tests and gas checks pass.

## Late folding

On the staking benchmark the early static pass increased CASM text lines
by 4.43%, versus 0.35% on the same compiler without static folding.
Test delaying evaluation until after specialization. Limit propagation
of folded hashes to hash chains and storage base conversions. Compare
the 92 tests, 256 dynamic comparisons, staking program and both signature
suites with the previous observations. Prefer less specialization only
if it preserves useful execution gains.

## Consecutive divisions

Extend the bound witness to a second division when the first output
is widened and reused as dividend. Require an actual SSA operand with
a zero-based bounded type, and check that the new type is contained in
the old. Keep other consumers on the original type. The expected wins
are high-word narrowing after splitting u128 into u64 and u32 and low
residue slices in a hash chain. Compare with both the previous release
and the single-divisor pass. Check outputs on generated boundaries.

## Application candidate

Combine consecutive typed divisions with the late hash variant. This
compares directly with f8bc09b8f. Keep the original fixed judge unchanged,
run the 92 applications, all active core tests, both Jezero signature
suites, arithmetic boundaries, static hash oracle, exact CASM replay
and short-loop checks. Include staking and instruction footprint.
Retain earlier comparisons even if this combination improves on them.
Report per-test regressions alongside the totals of the 87 upstream tests.
The totals weight each test once, with no production traffic assumption.

## Emitted arithmetic

Check the exact emitted code for u64 → (u32,u32) and u128 →
(u32,u32,u64). Treat hint outputs as adversarial. Require independent
range constraints, field reconstruction, unwrapped arithmetic and exact
limb extraction. Check the full instruction template including register
offsets, range-check pointer increments, panic tag and returned cells.
Mutate the template to ensure the receipt check fails closed. This is a
restricted CASM check, separate from compiler and Cairo VM soundness.

## Specialization guard

Folding after local specialization removed the two application-level
memory-hole regressions. The full staking output still grew. Test a
stricter gate on 9b9d9d6cd. Do not introduce a folded path in a compiler
clone specialized for particular arguments. Keep the optimization in
the original function and in ordinary callers after inlining. Evaluate
staking size first and the full 92-test suite. Reject if it loses
substantial storage savings or leaves excessive code growth.

## Independent validation of the application candidate

Repeat the full payment and SHRiNCS ABBA runs. Also generate 256 new
seeds with chained division and remainder, mixed consumers at full and
narrow widths, and branch-dependent narrowing of the result. Compare
against Python integer arithmetic with independent random nonzero
divisors, the eligibility boundaries, zero and the maximum dividend.
Check both compilers in alternating order and retain all slow cases.

## SHRiNCS residue check

Apply the split constraint argument to the BLAKE2s residue calculation.
Cover 135 and 143 followed by 128. Require the second calculation to read
the remainder cell from the first group. Check exact compiled standalone
kernels and reject a quotient substitution and a shifted range offset.
The standalone inputs model the arithmetic, excluding the account,
message packing, call frame and cryptographic assumptions.

## Contract artifacts

Compile actual class artifacts without test features. Use Jezero counter,
storage maps, both SHRiNCS account variants and the upstream ERC20.
Compare ABI and entry-point selectors across the two versions. Require
successful Sierra deserialization and check the pinned compiler's default
allowed libfunc list. Count Sierra field elements and compiled bytecode
words and retain compiled class hashes, which can change. Report any
unsupported feature independently. This omits deployment and fees.

## Consumer edit latency on the selected build

Compare a complete snapshot replacement on f8bc09b8f with a validated
snapshot on 0068638b6 using the same 496-file staking edit sequence.
The old compiler lacks the refresh API, so remove its unreachable call
from the old driver only. Verify every warm canonical Sierra output
against a fresh database on its own compiler. Require that all 13
programs differ within each arm. Keep enumeration, reading, update and
Cairo compilation in the timed region. Exclude serialization and CASM.
Record eight ABBA cycles, the opposing medians and paired ratios.
The machine is shared with other work. Report contention explicitly.

## Scarb consumer follow-up

The two comparisons against upstream gave opposite four-thread edit
signals. Reuse the exact release binaries from the previous fork and
specialization-guard screens. Run the existing isolated, offline Scarb
probe for 16 ABBA cycles on both thread counts. Require the same
canonical Sierra and exact CASM within each build as in the original
receipts. Record wall, CPU, RSS and size. Treat small or inconsistent
effects as inconclusive. This is a supplementary consumer comparison.

## Cold contract builds

Run the same non-test class drivers in 12 more ABBA cycles. Time a new
process per build, including startup, compilation from source, Sierra
validation, CASM generation, compiled class hashing and output. Require
each ABI digest, selector list, size and compiled hash to match the
original receipt. Report wall and CPU for all seven workloads. Exclude
project materialization, dependency resolution, Scarb and deployment.
Use matched cycles and preserve slow and noisy results.

## Marginal transfer and balance costs

Separate deployment and checks from the incremental cost of another
call. Use the same deployed ERC20, dynamic loop body and assertions at
0, 1, 2, 8, 64 and 256 calls. Measure transfer and read paths separately.
Report a per-call estimate only if all five adjacent slopes agree for
each arm, including reported syscalls. Keep loop and dispatcher overhead
in the estimate. Require exact expected balances and supply.
