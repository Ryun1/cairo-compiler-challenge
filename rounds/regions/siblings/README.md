# Stable syntax identity on short and wide child lists

Before implementation. Standalone comparison on c3f906e73
(confluence). Existing profiles in ../contracts used 7a0401814
before several non-syntax changes. In those release profiles
`SyntaxNode::get_children` is present in 131 of 2,843 application
compilation samples and 176 of 1,838 staking compilation samples.
Within the same compilation filters, the lazy child query accounted
for 71 and 135 samples, and `collect_children_into` for 58 and 47
respectively. These inclusive counts can overlap. They indicate
where to investigate and limit expectations for whole-project gains.

The child constructor reserves a temporary vector for every nonempty
list, even when all children have the same key. It also scans all
distinct keys already seen in source order, taking quadratic work on
wide lists of distinct declarations. Keep a fixed small number of
distinct entries inline, with an unordered map for further keys.
Never iterate the map. Each key is still the exact pair of kind and
borrowed key-field slice, compared structurally. Every assigned index
must be the count of preceding siblings with precisely that key.
Preserve order, contents, chronology across edits, spans and parent
identity. No new syntax kinds or query boundaries. Keep any experiment
with larger eager query arenas separate from this index change.

Check the count rule independently in Lean and Rust. Include edits
crossing the table boundary both ways, non-key body changes, repeated
declarations, paths, separators and mixed short and wide lists. Compare
Sierra, diagnostics, resource counters and incremental classes against
the original compiler and fresh compilations. Measure distinct,
repeated, mixed and small cases separately using the production parser,
including the effect on whole parse plus materialization. Also measure
allocation requests and release CPU through actual Starknet and staking
compilation. Use interleaved fresh processes, publish adverse controls,
and separate isolated constructor improvements from developer-facing
project measurements. The candidate is expected to preserve every
generated instruction and resource counter.

**Additional controls before paired measurement.** The artificial
module lists use 4, 18, 512, 2048, 8192 and 32768 method declarations.
A control-only run exposed the quadratic tail on the largest case.
Ordinary source files are much smaller. Also validate a complete
traversal of real source trees, including terminals. Include the
largest function-count tests from corelib, Starknet and the pinned
staking project, plus production integer and library sources. Count
requests on this traversal as a separate allocation measurement.
Measure typical compiler behavior independently with the existing
Starknet and staking clients. The traversal deliberately visits nodes
that an ordinary type-checker may skip.

## Implementation and checks

The compiler change is dbba0a6678b1ccd8ff2ec56ecb78797cc4b216fe.
A clean git am replay on c3f906e73 reproduced tree
573755502149a3ce7ae6851c1a007c2a82fc7393.
`SiblingCounts` holds the first eight distinct keys encountered
and their current counts. A new key fills the first vacant slot.
Once full, the remaining keys live in a lazily constructed hash map.
No key moves and no slot is reused. Long lists of repeated keys
do not force a proportional temporary allocation. Only existing
source order chooses indices. Hash collisions still require exact
structural equality and there is no iteration over the map.

[Counts.lean](Counts.lean) checks the old count returned on a hit,
independence of all other keys, exact count after any prefix and
the bound on inline probes. The abstract key includes all key-field
IDs. The model treats the overflow map as an exact function and an
unused suffix as implicitly zero. The proof makes no claim about
hash lookup worst-case latency, Salsa memoization or Rust memory
safety. Inline comparisons are bounded by eight per child. An
overflow access can follow, so expected work on lists of distinct
keys becomes linear instead of quadratic with ordinary hashing.

The parser tests independently scan preceding siblings of every
visited node and compare exact keys, parent, ordinal and offset.
The edit test inserts and removes twenty differently named siblings
before two identical declarations with distinct bodies. Both
tracked identities stay stable while the absolute position changes.

```sh
./scripts/rust_fmt.sh
./scripts/clippy.sh -p cairo-lang-parser -p cairo-lang-syntax
cargo test --release --locked --lib -p cairo-lang-parser -p cairo-lang-syntax
```

The two packages passed 75 parser and four syntax tests.

## Measurement boundaries

For [sibling.rs](sibling.rs) each fresh process generates one
module shape and processes one or more copies using a new parser
database each time. Include initial database creation, parsing
and materialization of the top-level item list in the total.
Report the nested list materialization timer separately. The input
string construction, checks, destruction and hashing are outside
the timers. Repeated names check parsing and stable identity only.
They need not pass semantic analysis. The independently expected
ordinal for a name cycling every d items is floor(position / d).
Each item's exact byte span and order are checked too.

[census.rs](census.rs) uses real input with no source edits. The
allocation meter counts traversal and its result vector. Subsequent
validation recomputes every ordinal by an independent linear scan,
checks all child and parent references, all relative offsets and
field slices, and digests the source and ordered shape, kind, offsets
and ordinals. The process allocator reports aggregate allocation
requests, including reallocations, and requested bytes including
positive reallocation growth. These do not measure peak live data.

The two ordinary projects use [the previous compiler and allocation
drivers](../contracts/README.md) with the current pair of release
graphs. No custom size callbacks or duplicate lowering are installed.
The timer within the compiler process covers database setup through
return of the Sierra program. Process CPU, RSS and wall include
writing raw and canonical Sierra. Source pins, command identities
and generated programs must match within each comparison.

## Parser controls

Five ABBA cycles, fresh release processes, Apple M4 Max, macOS
15.3.1, Rust 1.97.1, one Rayon worker. Each cell reports per-module
medians over ten processes per arm in microseconds, the relative
change and the number of cycles where the candidate mean was
lower. Process values average the iteration counts in
[parser.json](parser.json) for short cases.

| Shape | Top-level child list μs | Through parsing and item list μs |
| --- | ---: | ---: |
| 4 distinct | 0.57 → 0.57 (-0.08%, 4/5) | 28.85 → 28.51 (-1.19%, 3/5) |
| 18 items, 9 distinct | 2.40 → 1.52 (-36.54%, 4/5) | 67.76 → 42.69 (-37.00%, 4/5) |
| 8,192 items, 4 distinct | 719.44 → 728.19 (+1.22%, 2/5) | 13827.96 → 13959.71 (+0.95%, 1/5) |
| 8,192 items, 1,024 distinct | 3231.44 → 829.69 (-74.32%, 5/5) | 15921.31 → 13310.04 (-16.40%, 5/5) |
| 512 distinct | 182.24 → 81.21 (-55.44%, 5/5) | 1303.97 → 1245.34 (-4.50%, 3/5) |
| 2,048 distinct | 1757.38 → 227.25 (-87.07%, 5/5) | 6194.98 → 3295.32 (-46.81%, 5/5) |
| 8,192 distinct | 33995.23 → 997.90 (-97.06%, 5/5) | 52888.65 → 15637.56 (-70.43%, 5/5) |
| 32,768 distinct | 772369.19 → 5847.58 (-99.24%, 5/5) | 833071.40 → 68824.60 (-91.74%, 5/5) |

On the largest generated list, materialization alone was 132 times
faster and total time through parsing and materialization was 12.1
times faster. These are synthetic scalability results. The short
threshold case illustrates variability on this busy host. Most of
that total difference was outside the modified call. The long
four-name control slowed by about 1%.

### Whole projects

Five ABBA cycles per uninstrumented project. One-minute system
load averaged 29.48 to 35.83 across process launches on this
14-core host. The source code and project test settings are
unchanged. The Starknet test compiler produced 862 functions
and 129,552 statements. Staking produced 535 functions and
84,417 statements.

| Project | Compiler elapsed ms | Process CPU ms | RSS MiB | Wall ms |
| --- | ---: | ---: | ---: | ---: |
| Starknet | 8167.48 → 8448.66 (+3.44%, 2/5) | 5431.80 → 5407.82 (-0.44%, 2/5) | 1261.25 → 1264.48 (+0.26%, 1/5) | 8368.58 → 8749.72 (+4.55%, 2/5) |
| Staking | 8188.07 → 7792.58 (-4.83%, 4/5) | 4554.37 → 4516.06 (-0.84%, 1/5) | 1194.41 → 1195.34 (+0.08%, 1/5) | 8364.09 → 7969.10 (-4.72%, 4/5) |

One ABBA cycle per instrumented project, same release graph.
All original and canonical Sierra digests matched.

| Project | Allocation requests | Requested bytes |
| --- | ---: | ---: |
| Starknet | 45,125,114 → 44,475,948 (-1.44%) | 6,851,367,183 → 6,806,124,961 (-0.66%) |
| Staking | 33,107,942 → 32,302,342 (-2.43%) | 4,260,113,694 → 4,201,726,714 (-1.37%) |

Each ordinary compilation saved over 600,000 allocator calls.
Wall time moved in opposite directions. Neither CPU nor peak
memory showed a reliable improvement across these applications.

### Full syntax traversal and editor results

The [five source files](census.json) span corelib's public module,
production integers, integer tests, Starknet contract tests and
staking tests. The comparison checked 522,466 child edges and
232,543 nonempty parents. Only 85 of those parents exceeded
eight keys, with 656 distinct keys at the largest one. One
additional ABBA cycle over this traversal reduced allocations
from 1,808,366 to 1,576,026 (-12.85%) and requested bytes from
180,650,556 to 164,105,792 (-9.16%).

The existing [editor driver](../../snapshots/client.rs) exercised
five cycles of twelve states per process. Every class, ABI and CASM
matched a clean compilation. Taking each process median after the
first edit, then each pair mean, then the median across cycles,
submission through CASM took 80.00 → 79.13 ms (3/5) and peak
RSS was 776.67 → 776.08 MiB (5/5). The roughly one millisecond
edit difference was smaller than cycle-to-cycle variation.

Ten diagnostic fixtures in both default and avoid modes matched
on status, stdout, stderr and any Sierra output before temporary
prefix normalization. All 87 application and 738 active corelib
resource vectors matched in ABBA and three tests stayed ignored.

## Reproduction

Use `python3 bench.py` and `python3 census.py` here to review
the receipts and Lean 4.36.0 model. For a fresh Darwin capture
use workspace/confluence and workspace/siblingindex at the
commits in [projects.json](projects.json). In each tree use
`OPENSSL_DIR=/opt/homebrew/opt/openssl@3 CARGO_BUILD_JOBS=1 cargo build --release --locked -p cairo-test -p cairo-compile -p sierra-compile`.
Keep the release graphs and workspace/base, then from here run

```sh
python3 ../../flow/staking_setup.py
python3 bench.py --run /fresh/path
python3 census.py /fresh/path/census.json
```
