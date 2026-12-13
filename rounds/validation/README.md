# Translation validation across complete classes

Use the release compiler c0aa387ee from the radix round and the same seven
contract inputs. Before collecting data, expect bounded arithmetic to
lower to deferred CASM expressions. Inspect actual input types, argument
cells and result cells in the compiler's per-statement debugging data.
Check every bounded integer addition, subtraction and multiplication,
including specializations that existed before the latest change. Where
the result is materialized, compare emitted bytecode with the expression.
Record gaps explicitly. Expect wide products with overlapping input
ranges or an unsigned overflow to retain their verifier. No VM timing
or execution gains are expected from a validation tool.

The intended proof boundary is a statement with typed inputs, including
field arithmetic, registers, immediates and result bounds. Reuse checked
arithmetic and the original wide multiplication relation. Require the
same compiled hashes as the independent application run. Recompile and
recheck exact matches, and test altered inputs, outputs and bytecode.
Keep the judge unchanged.

## What passed

The [receipt](receipt.json) records the identical arithmetic observations
from two builds of each class in opposite orders on an Apple M4 Max,
macOS 15.3.1, Rust 1.97.1 and Lean 4.36.0. It uses the release compiler
`c0aa387ee01e84c293d9b4f0400d6df2f17bc973`. The seven compiled hashes
match the [independent class comparison](../radix/classes.json) against
the same pinned Jezero and Cairo sources.

| Class | Bounded add | Sub | Mul | Upcast | Stores | Drops |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SHRiNCS SHA-256 | 91 | 58 | 50 | 706 | 198 | 27 |
| SHRiNCS BLAKE2s | 95 | 58 | 59 | 757 | 211 | 21 |
| ERC20 | 2 | 3 | 0 | 5 | 5 | 0 |
| Storage maps | 0 | 0 | 0 | 3 | 0 | 0 |
| Counter (three configurations) | 0 | 0 | 0 | 0 | 0 | 0 |
| Total | 188 | 119 | 109 | 1,471 | 414 | 48 |

The coverage denominator is every invocation of bounded_int_add,
bounded_int_sub, bounded_int_mul and upcast in these seven serialized
Sierra programs. The extractor counts all libfuncs independently of its
filter and the checker reconciles that inventory. The counts are static.
They include older optimizations and source operations. The three counter
classes contain no covered operations and provide no arithmetic evidence.

Some expressions survive across branches. A single producer can have
several mutually exclusive uses. Of the 416 producers, 25 have multiple
terminal observations, and two are only dropped. All 109 products have
a store. The 462 arithmetic obligations include 48 drops and 414 distinct
stores, of which 15 occur after earlier cells in the same aggregate store.
188 observations require a nonzero change to the allocation pointer
before consumption. This is why simply checking the instruction next to
the producer would miss important cases.

## What the checker proves

1. [extract.rs](extract.rs) deserializes a Starknet Sierra class and
   obtains compiled bytecode with the existing compiler debug API. It
   records input and result types and checks that the four supported
   operations emit zero instructions and leave the allocation pointer
   unchanged at their definition.
2. For each arithmetic result the extractor follows the variable and its
   cell within any enclosing aggregate until it reaches a store or drop.
   It visits all branch successors, accumulating the per-edge allocation
   pointer changes, and checks that two paths meeting at a shared use
   agree. It verifies the stored reference, instruction span and absence
   of hints on the store. Unknown changes, cycles in this traversal and
   unsupported consumers fail the run.
3. [Translation.lean](Translation.lean) proves exact unsigned interval
   arithmetic for non-wrapping operations under 2^128. It checks that
   each deferred producer and consumer references the correct operands
   after offset adjustments. Each widening must preserve its expression
   and fit its destination interval. This includes widening to felt252.
4. For stores, Lean decodes the raw instruction words and checks all
   register, offset, immediate, arithmetic, allocation and opcode flags.
   It proves that the resulting assertion holds exactly when the stored
   field value equals the mathematical result, assuming typed inputs
   and a canonical destination field value. This includes the inverse
   equation used for subtraction. The product theorem also relates every
   certified multiplication to the [original wide verifier](../radix/Verifier.lean).
5. [validate.py](validate.py) runs the Lean kernel on each concrete
   condition. [review.py](review.py) additionally requires rejection
   of all 64 single-bit mutations of one instruction and 14 other changes
   to offsets, immediates, operands, expressions and types. The generated
   Lean source digest and theorem dependencies are retained in the receipt.

The proof assumes the typed Sierra inputs, memory model, compiler debug
metadata and the Rust and Python extraction and traversal. It does not
prove source-to-Sierra correspondence, the complete control flow, gas,
other instructions or the compiler itself. The bytecode checks cover the
identified arithmetic stores. An unsupported signed range, multi-cell
cast or unhandled use stops validation. No runtime performance claim or
change to the normal compiler path is part of this experiment.

## Reproduction

From the challenge root, replay the saved checks with Lean 4.36.0 and
run the structural rejection tests and challenge tests.

```sh
python3 rounds/validation/review.py
python3 -m unittest discover -s rounds/validation
python3 -m unittest discover -s tests
```

For fresh extraction first follow the [radix setup](../radix/README.md).
Use the matching clean workspace/radix checkout, workspace/base and
adjacent Jezero checkout. Rebuild the classes, compare the complete
class and observation data with the receipt and replay Lean.

```sh
python3 rounds/validation/review.py --rebuild
```

To check an additional local Sierra contract class, link the extractor
against the same release build. Supply a Sierra class JSON containing
the full program and entry points. The tool compiles that class to CASM
locally and reports the resulting compiled hash and checked counts.
The standalone command requires at least one covered operation across
the supplied inputs. It does not compare the hash with a deployment.

```sh
python3 rounds/flow/link.py workspace/radix workspace/validate-class "$PWD/rounds/validation/extract.rs"
python3 rounds/validation/validate.py workspace/validate-class "$CLASS_JSON"
```
