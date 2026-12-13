# Transitive comparisons across two compiler bases

Before measurement. Compare the integrated optimizer at 23162d5c28fc42e5c0f75bf4002d70b90230cbdf
to af2058f56c179ff71c60c061ea736c0134499f9f, and an isolated port on
5972a12ede7ef3e197da187f10c5ff20ca47278b against that unmodified
baseline. The expected win is removing later guards whose result
follows from the executed comparisons and successful or wrapped
unsigned arithmetic. A strict edge can exclude equality, weak order
alone cannot, and facts about the arm that failed a comparison have
the opposite direction. A later method may still observe the actual
difference or wrapped result. Never accept changing a failure payload,
return, observable prefix or a sibling branch on that basis.

Capture Sierra, CASM, serialized words, entry tables and hints for
both pairs in interleaved order. Where one checkout lacks assembler
libraries, require that its backend is unchanged and that its pinned
Sierra CLI emits byte-for-byte matching CASM for each input. Cover
signed and unsigned extremes, aliases, ties and nontrivial joins.
Exercise adverse witnesses and direct edits. Seek machine-checked
symbolic branch paths over actual code and independently computed
order certificates. Report any growth, stale facts or unsupported
paths. This is restricted emitted-code assurance without gas or
end-to-end prover claims.

## Observations

The standalone change is 16cd0d6e568ca5f4fca6442813e1cf7173016d7b.
Each pair passed two A and two B captures in ABBA order and a separate
host replay. Both candidates produced the same CASM, serialized words
and hints on all ten modules despite different Sierra identifiers.
The compiler change does not rely on any of the integrated stack's
other passes for these outcomes.

| Per 180-method comparison | Integrated | Standalone |
|---|---:|---:|
| Module words, including helpers | 12,141 → 9,516 | 12,506 → 9,516 |
| Instructions over sampled triples | 1,418,563 → 1,327,158 | 1,429,968 → 1,327,158 |
| Range checks over sampled triples | 177,572 → 166,176 | 180,994 → 166,176 |
| Shorter traces | 32,416 | 33,782 |
| Rejected wrong comparison witnesses | 2,675 | 2,690 |

For each pair there were 102,390 input triples, including 10,770 panics.
No case grew in instruction count or range checks. 120 methods shrank
and the 60 controls were unchanged after normalizing the relocated
constant panic calls. The byte-width wrap probes additionally covered
all 65,536 argument pairs for each of addition and subtraction, checking
both wrapped outputs and overflow tags. These exhaustive checks are
excluded from the resource totals. The measurements are from an
independent word interpreter, without gas instrumentation or proof
timing, on an Apple M4 Max running macOS 15.3.1.

| Example | Integrated baseline steps | Standalone baseline steps | Both candidates |
|---|---:|---:|---:|
| Signed i128 window (1, 2, 3) | 19 | 19 | 14 |
| Signed i128 three-way tie (1, 1, 1) | 11 | 11 | 8 |
| Signed i16 fork (1, 2, 3) | 18 | 18 | 13 |
| u16 add (65,535, 2) | 21 | 21 | 10 |
| u16 add (3, 4) | 10 | 16 | 9 |
| u16 subtract (1, 2) | 17 | 17 | 10 |

The live difference still executes. On the weak-order-only path the
tie can still panic. The tests include joins where preceding branches
convey incompatible facts. The standalone pass additionally skips
functions with more than 256 blocks to limit dominator costs. These
modules only test smaller functions and cannot establish a worst-case
compile-time bound.

An early oracle expected the local singleton array in `post` to allocate
before the guards. Both compilers delayed this pure allocation to the
successful arm. The gate checks the 990 returned log-prefix writes and
the exact panic payload on rejected inputs. There is no earlier external
log in this example.

## Proof and replay boundaries

- Each arm's actual Sierra CLI must match the complete CASM text,
  including hints, from the baseline's serializer. Only lowering
  changes are allowed in the isolated diff. `capture_order.py` checks
  revisions, release binary hashes and repeatability. Each input is
  checked against its numeric entry and separate named Sierra output.
- `Original.lean` models the source outcomes. `source_order.py` proves
  equality to the 14 explicit decision trees for arbitrary integers,
  with unsigned input bounds for wrap operations. The same trees drive
  `paths_order.py`. Every branch choice checks the exact symbolic
  comparison operand, range-check sequence, return frame, cursor,
  local log and panic value in the Lean model. The signed difference
  proof handles unequal negative inputs directly. The unsigned predicate
  from crestcheck establishes range-check
  admissibility. Compare.lean handles AP+1 writes. Arithmetic guards do not assume binary witnesses.
- 370 candidate paths per variant reduce to 105 unique kernel goals
  after checking identical word sequences and identical expected states.
  We omit the unused code prefix and, for methods without calls, the
  following methods. All jumps are forward and relative. No instruction
  or relative offset is patched for this replay. The bytecode gates
  target the changed methods. Baselines and unchanged controls have
  independent concrete checks. On each comparison 1,340 additional
  executions used P−1 as the nonzero flag. `adverse.py` detects 130
  edits per pair covering swapped subtraction inputs, spurious ties,
  a corrupt wrap tag or a changed tie panic.
- The hand transcription of source methods, generation of formulae
  and binding of labels, thresholds and hints are trusted. The
  correspondence of the restricted instruction models with the VM
  is outside these proofs. The optimizer implementation and arbitrary
  programs are not verified by this finite set.

From the challenge root, using Python 3.14 and Lean 4.36, run the
offline checks as follows.

```sh
python3 rounds/ordercheck/replay_order.py integrated
python3 rounds/ordercheck/replay_order.py standalone
python3 rounds/ordercheck/adverse.py
python3 rounds/ordercheck/source_order.py
python3 rounds/ordercheck/paths_order.py
# Also reproduce ABBA with the four release trees and baseline rlibs
python3 rounds/ordercheck/capture_order.py integrated
python3 rounds/ordercheck/capture_order.py standalone
```
