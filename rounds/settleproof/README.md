# Verify recursive billing arithmetic in the kernel

Before the run. Extend [the weighting proof](../stakeproof) to the
[Billing](../regions/linerates/billing/lib.cairo) settlement loop
emitted by 1e9337250. This public method is a benchmark contract, not a
deployment. Do not attribute performance to this verification work.

Check all five bounded divisions in the loop, the 128-bit charge and
discount narrowing, subtraction in both the single and double width
domains, branch and error order, and the actual recursive continuation.
Use induction on a well-typed span of lines where possible. Preserve
the initial and updated balance, exact panic payloads or success
result and changed RC usage. Explicitly delimit treatment of gas,
array and state access, caller/callee and hint assumptions. Reuse
the existing compiler, captures and judges read-only. Reject changed
code including incorrect AP, borrowed limbs and repeated rows.
Keep missed and unsupported cases separate from accepted ones.

## Independent review

Run `python3 rounds/settleproof/settle.py` from the challenge root with
Lean 4.36.0 on PATH. No compiler checkout, Python package, network
or prebuilt proof objects are needed. To inspect the generated Lean
module instead, pass `--emit /tmp/BillingImage.lean` with a new path.
Its SHA-256 is
`e7d3065c0be943746e5948c4faee457d4c32201d738e8da561a32cd76f6582e6`.
This identifies the generated module only. It imports the proof
sources here and in adjacent rounds, which must be inspected too.

The retained [Billing export](../regions/linerates/billing.json.gz)
identifies the class, entry, calls, words and hints. The reader pins the
compiler revision and export digest and checks the call at word 226
from the entry at 161. Verification begins at word 980. It covers all
268 words there and 37 more across six panic helpers and the allocation
helper. It includes both recursive calls and all 13 associated hints.

## What the theorem says

- [Settlement](Settlement.lean) defines the theorem discharged for
  that image. Kernel reduction checks the layout, word and hint coverage,
  and equality of the computed symbolic tree to [the expected tree](Terms.lean).
  Missing coverage fails even on impossible branches. The script builds
  proof objects afresh and checks the reported axiom sets. No result of
  executable evaluation is fed back as a proof.
- [Machine](Machine.lean) interprets the relevant opcodes, AP/FP
  addresses and tagged pointers. Nonempty spans permit four input
  reads. Each continued iteration passes exactly the residual span,
  checked RC position, balance and gas, makes a recursive call and
  returns directly. Helper calls allocate a one-word panic array with
  checked bounds. Freshness and single assignment constrain stack writes.
- The three variable and two constant division windows use the earlier
  [variable](../stakeproof/Sound.lean) and [constant](../ratiocheck/Kernel.lean)
  judges. Their constraints force both outputs, admit the prescribed
  witnesses and account for adjacent RC cells. [Cover](Cover.lean)
  excludes even partial paths to invalid preconditions under arbitrary
  arithmetic hints. [Charge](Charge.lean) and [Debit](Debit.lean)
  prove the checked one-row result, including the denominator split
  at 2⁶⁴, both narrowing failures and a borrow from the high balance limb.
- [Loop](Loop.lean) lifts this to lists of any admitted length. In both
  prescribed and arbitrary arithmetic-hint modes the possible results
  are exactly the singleton specified by [Billing](Billing.lean) and
  its recursive reference. These include RC count, returned gas,
  ordered panic tags and output limbs. For any outcome the RC count is
  at most 18n + 1 for n rows. Success uses 15n + 1 through 18n + 1,
  costs 7,120 through 8,360 gas per row and refunds 700 at the empty
  span, all measured at the loop boundary only.
- [Policy](Policy.lean) independently projects the result to a plain
  natural-number balance or the first arithmetic failure. Initial loop
  gas of at least 8,360(n + 1) suffices, including the final empty call.
  With lower gas the metered theorem still accounts for the actual
  order of exhaustion, division by zero, charge overflow, discount
  overflow, u128 underflow and u256 underflow.

## Assumptions and adverse checks

Inputs use u128 amount and denominator, u32 units, u16 basis points
and two u128 balance limbs. Gas is a natural whose value plus 700 fits
u64. The span has 4n cells with 4n < 2⁶⁴, aligned, immutable and
contiguous with correctly paired start/end pointers. The proof assumes
space for the execution, fresh stack relative to the input frame,
disjoint builtin and input segments and a fresh segment for allocation.
Recursive calls rebase the frame and RC segment at the verified call
arguments. Arithmetic witnesses may be hostile. Pointer provenance and
the segment allocator remain part of the machine model.

The result relies on JSON extraction, the hand-written decoder and
symbolic machine semantics, and correspondence between the specified
integer policy and the source. It does not prove the wrapper, calldata
deserialization, storage reads or writes, external VM, prover, AIR or
gas schedule. The contract is an authored workload. No production
deployment or application speedup follows from this proof.

Seventeen separate kernel decisions reject targeted edits to the
captured code, including the gas check, a zero cursor increment, both
division stages, borrow handling, a changed recursive call or return,
and panic data. An additional executable test rejects 610 bit flips
(bits 0 and 63 of each word) and all 13 individual hint removals without
using the pinned digest or hint-count check. These are sampled changes,
not a theorem that all changes alter behavior. No tested change escaped.
