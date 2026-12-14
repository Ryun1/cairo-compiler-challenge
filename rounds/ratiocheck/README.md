# Verify wide scaled division after integration

Before measurement. Use compiler 929846111cfb9d0155c84fe78bb58f143d1dc73a
in workspace/solstice and baseline 482fea4d1d22856919776b4846aa75bc0b1a82f9
in workspace/meridian. This tests the integrated compiler. The isolated
pass has an [earlier proof](../regions/commission) for both arithmetic
plans and an encoding check of two real contract wrappers at divisor
10,000. Here independently check the actual one- and two-stage bytecode
on additional methods and divisor boundaries.

For x < 2^128, y < 2^64, 2 ≤ D < 2^58 and either rounding mode, the
source computes Q = floor((x*y + bias)/D), with bias zero or D-1. It
returns Some(Q) exactly for Q < 2^128 and None otherwise. Aim to check
that the division cells, RC writes, assertion addresses, branch flags
and joins in real output bind the result to this specification. Treat
quotient, remainder and choice flags as arbitrary field elements. Check
completeness for the normal hints. Include the threshold for one versus
two stages, narrowing failure, both operand orders, constants, previous
RC use and earlier failures. Reject malformed evidence and retain any
unrecognized shape or unexpected output. Independently compare concrete
typed VM outcomes. No speedup from this checker is claimed. No claims
about proof generation, arbitrary caller preconditions or other backends.

## Evidence

The inputs in `ratios.py` target the two directions of the quotient
boundary. If a multiplier's type or constant cap is at most D, the
quotient is always representable. Otherwise the high division uses
D × 2^64, followed by a check that its quotient is below 2^64. A low
division by D then uses the high remainder. Earlier checked increments,
later checked increments, the overflow fallback, and changing input
order are visible in caller code. The ceiling and floor helpers come
from the commission controls. New oracle calculations use `divmod`
followed by an increment only for a nonzero ceiling residue.

Both compilers use identical sources. Named Sierra binds method names
to ordinals in numeric Sierra. The extracted method offsets, assembled
words and serialized hints come from the pinned release libraries.
Generated CASM must agree with the standalone assembly CLI. Each image
capture and the common VM execution run twice per arm in A B B A order.
The host was an Apple M4 Max running macOS 15.3.1, Rust 1.97.1, Python
3.14.6 and Lean 4.36.

### What the proof models

Let R = 2^128, K = 2^64, and P be the Cairo field modulus. For one
division of N by D, the four scratch slots hold q, r, s, t. The exact
constraints are

```text
0 ≤ r < R
s = (r + R - D) mod P, 0 ≤ s < R
0 ≤ q < R
t = q D mod P
N = (t + r) mod P
```

The first range check prevents a residue near P from wrapping back
into the range of the second. The third rules out an oversized
quotient that could make a different integer numerator agree modulo
P. For 0 < D < 2^122 the checks leave a unique tuple exactly when the
integer quotient fits. This argument needs no prior 128-bit bound on
the numerator. The high divisor D × K obeys this limit even at the
largest legal denominator.

The failure branch proves high = mark + K modulo P for a fresh
range-checked mark. The success branch requires a range check of
high + R - K modulo P. When high is already a checked u128, these
tests partition the domain exactly. The choice flag is only compared
to zero. Every nonzero value is equivalent. The failure branch stops
after four range checks and the success branch consumes seven.

`Slots.lean` characterizes all four cells for a single stage and the
complete two-stage tuple with an optional lower division. It links
the original checked rounding and narrowing semantics through
`Ratio.lean`. `Kernel.lean` uses the existing instruction decoder and
register model to inspect the actual eight-word division windows and
derive the addresses of the three range-check cells. It gives a
satisfying scratch extension for every representable quotient.
`Narrow.lean` covers the conditional jump, both mark equations,
both RC accesses and the relative target of the failure jump.

The Python wrapper check in `windows.py` verifies registers, literals,
AP updates, the deployment of scratch windows, both return edges,
the single panic helper and every supported hint. It also checks
the instructions on syntactic branches never executed by the chosen
inputs. The proof generator checks each emitted division and
narrowing window against the corresponding Lean decoder.

The trusted boundary includes the typed input ABI, the compiler's
mapping of the source helpers to the intended operation, the
extraction of addresses and hints, the Python wrapper checks, the
instruction model, disjoint stack frames and fresh range-check
cells. The Lean statements do not formalize the entire wrapper,
the Cairo AIR or the full compiler. Nonoptimized controls receive
a comparison of their enclosing code after normalizing relative call
addresses and a concrete VM comparison.

## Observed boundary

The merged compiler emitted 34 one-stage and 38 two-stage methods.
Four controls with either an unqualified u128 multiplier or the first
excluded divisor retained the same outer words after normalizing
call destinations. The checker covers 2,638 words and 149 encoded
hints in the optimized methods and their shared panic routine. The
Lean kernel accepted 110 division windows with 20 distinct actual
divisors and 38 narrowing windows. The proofs use only propositional
extensionality, quotient soundness and classical choice. All 6,053
deliberate changes to those instructions, immediate arguments, jump
targets or hint placements and operands were rejected.

All 7,724 calls matched the independent host oracle and baseline VM,
including 1,314 None returns and 32 complete overflow panic packets.
In this targeted sample, 7,112 calls took fewer steps and 7,102 used
fewer range checks, with no increases in either metric. Memory holes
increased on 1,309 and decreased on 2,803 calls. These comparisons
include all changes between the two releases. The four fallback
methods accounted for 596 calls and are excluded from the word
interpreter results below.

The independent raw-word interpreter checked each of the 7,128
optimized calls against the VM's step count and typed return or
panic. It also reconstructed every ordered RC value and the final
pointer. Replacing each honest nonzero selector by P-1 preserved the
outcome and RC sequence. It reached 10,105 division hints and 4,210
narrowing decisions. All 54,735 attempts to change a witness failed
by a violated memory equality or range constraint. Attempts included
perturbing each quotient or residue, compensating a quotient change by
altering the remainder by D in either direction, dividing N+P instead
of N and inverting each selection. The script additionally constructs
counterexamples showing why deleting each individual range check from
the isolated division window would be unsafe.

The raw-word interpreter visited 1,696 of 1,708 instructions. The
other 12 comprise two downstream increment overflow handlers. Both
callers use a multiplier strictly smaller than the denominator.
`Slots.increment` proves that adding one cannot overflow for either
rounding mode under this stronger bound. The wrapper check still
inspects both handlers.

## Reproduce

The first three commands need no compiler build. They recheck the full
typed evidence, the extracted word obligations and mutations, and the
independent instruction-level replay.

```sh
python3 rounds/ratiocheck/check_ratios.py check
python3 rounds/ratiocheck/audit.py --lean
python3 rounds/ratiocheck/replay.py
```

Fresh capture requires the two clean pinned release trees with all
release libraries and CLIs under each local target directory. Prepare
the baseline runner once. The last command needs only that runner
and the archived images.

```sh
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/meridian --runner-dir workspace/ratiocheckrun/vm
python3 rounds/ratiocheck/check_ratios.py capture
python3 rounds/ratiocheck/check_ratios.py live --runner-dir workspace/ratiocheckrun/vm
```
