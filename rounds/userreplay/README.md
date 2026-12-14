# Check public Cairo methods on the same VM

Before measurement. Feed two pinned compiler releases (standalone order
and its join-aware successor) identical single-file Cairo programs. Then
run their Sierra using the **same** pinned Cairo runner and the same
caller vectors. Record full result and failure cells, instructions, RC
and other builtins, gas where the method has a gas builtin, memory holes
and module words. Canonicalize returned arrays by reading the actual
relocated segment, including all elements, so different pointers need
not imply unequal results. Fail closed on unknown layouts or effects.

The intended reusable gate accepts deterministic vector manifests
without modifying the source or inserting assertions into the measured
methods. A separate host oracle checks outcomes on real workloads in
this challenge, including transfers, malformed payloads, arithmetic
extremes and collection returns. Exercise an accounting program with
observable sorted values, independently check fault ordering and retain
unchanged and slower examples. Capture and replay A B B A. Record
negative tests to make sure altered results, panics, vector bindings
and images are caught. A common VM replay is evidence about observed
programs and inputs, separate from formal translation proofs. No timing,
universal equivalence or proof-generation claim.

## Result

The baseline is `16cd0d6e568ca5f4fca6442813e1cf7173016d7b` and the
candidate is `72e1ca6779bb528bdc9c5fef869da64b1c6f9aa3`. Both used the
baseline VM and gas model on an Apple M4 Max running macOS 15.3.1,
Rust 1.97.1 and Python 3.14.6. Each arm produced identical transcripts
on its two runs. A fresh A B B A replay reproduced those transcripts.

All 422 calls matched the independent host calculations, including 51
expected panics. The join-aware order pass saved steps in all 29
nonempty accounting cases. The two empty cases and all 391 controls
were unchanged. No measured resource increased in this set.

| Example | VM steps A → B | Range checks A → B | Gas used A → B | Memory holes, both |
| --- | ---: | ---: | ---: | ---: |
| Accepted, bill.full.1024 | 51,233 → 42,017 | 8,193 → 5,121 | 5,707,390 → 4,570,750 | 1,069 |
| Rejected, bill.limited.1024 | 51,227 → 42,011 | 8,192 → 5,120 | 5,708,090 → 4,571,450 | 1,069 |
| Signed postings, post.1024 | 47,125 → 40,981 | 5,801 → 3,753 | 5,134,260 → 4,376,500 | 1,580 |
| Transfers, process.13 | 3,869 → 3,869 | 385 → 385 | 481,910 → 481,910 | 481 |

The 1,024-row successful bill saves 18.0% of VM steps, 37.5% of range
checks and 19.9% of metered gas. The two-method invoice module shrank
from 467 to 357 assembled words. Other module sizes were unchanged.
This is a new example containing explicit redundant safety checks
after selecting caps. These percentages do not characterize typical
applications. The controls include 216 transfer calls, 16 payload
processing calls, 134 divisions, 10 upstream Fibonacci examples and
15 BLAKE2s cases. See [SOURCE.md](SOURCE.md) for provenance.

## Inspect and rerun

Run from the challenge root. The first three commands need only Python
and the repository. The last one executes the stored numeric Sierra
using an existing local runner.

```sh
python3 rounds/userreplay/replay_user.py check
python3 rounds/userreplay/replay_user.py check --id bill.full.1024
python3 rounds/userreplay/challenge_user.py
python3 rounds/userreplay/replay_user.py rerun --runner-dir workspace/userreplayrun
```

`check` verifies archived digests, request and image bindings, typed
outcomes and the reference calculations. `challenge_user.py` verifies
that 18 alterations are refused. It recomputes the checksums on
semantic defects, including identical incorrect results on both arms.
`rerun` requires the VM to reproduce all recorded output and resource
cells. Calls are scoped to a fresh Starknet context and any syscall
causes rejection. Returned arrays are read from actual relocated VM
memory. Signed outputs must encode an integer in the declared range.
Panics are compared as complete sequences of field elements, including
the distinction between a budget fault and a later arithmetic overflow.

To create a local runner on another machine, build the pinned baseline
with release `cairo-test` including its Rust dependency libraries, then
run the following once. Choose a new output directory. Alternatively,
omit `--runner-dir` to link an ephemeral runner from the baseline.

```sh
python3 rounds/userreplay/replay_user.py prepare \
    --baseline workspace/uporder --runner-dir workspace/userreplayrun
```

The runner is linked in a separate directory using the dependency
fingerprints of that release. A cached executable must match its
recorded digest, runner source and baseline revision. Compiler
binaries and runner executables are excluded from version control.

## Compare a new program

Use a fresh bundle directory. Both clean compiler checkouts need
release `cairo-compile` and `sierra-compile`. A cached baseline runner
allows this comparison even if Rust libraries have been removed.
Full word capture additionally requires both release assembler
dependency sets. Use `--with-words` for that mode. The retained
five-module suite used full word capture. The three-case manifest
below passed the CLI-only path and a fresh VM replay after release
libraries had been reclaimed.

```sh
python3 rounds/userreplay/replay_user.py compare rounds/userreplay/example.json \
    --baseline workspace/uporder --candidate workspace/orderjoins \
    --runner-dir workspace/userreplayrun --bundle workspace/invoice-comparison
python3 rounds/userreplay/replay_user.py check --bundle workspace/invoice-comparison
python3 rounds/userreplay/replay_user.py rerun --bundle workspace/invoice-comparison \
    --runner-dir workspace/userreplayrun --id signed
```

Each program in [example.json](example.json) points to a single Cairo
file relative to the manifest. Each case specifies a unique ID, module,
method and positional arguments. Short method names resolve to
`module::module::method`. Supply a qualified name for other paths.
Optional `expect` values include either a decoded `ok` result or a
`panic` array of decimal felts. Without an expected value, the check
only compares the two arms. The optional gas budget defaults to one
billion. Gas used is the initial budget minus the runner's returned
counter for methods with a gas builtin.

Use JSON integers for canonical felt252 values, 8/16/32/64/128-bit
integers and boolean tags (0 or 1). Use lists for tuples, positional
structs, arrays and spans. Option uses null for None. Directly
nested Option values are rejected because Some(None) and None
would both be null. The decoder supports flat array elements and
fixed-size Option payloads. It
rejects unsupported layouts including nested arrays, arbitrary enums
and empty return values.

Use this differential test only on trusted local programs.
The Sierra signature parser, compiler, runner and Python decoding
remain in the trust boundary. CLI assembly checks that each Sierra
program compiles, while the common runner lowers and executes both
Sierra inputs itself. Assembled module sizes are separate static
measurements. The gate does not compare native execution, host time,
storage or fees. [joinordercheck](../joinordercheck) provides symbolic
checks on a separate set of compiled entry points.
