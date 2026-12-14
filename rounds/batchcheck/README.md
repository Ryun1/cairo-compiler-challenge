# Check batch accounting at the public method boundary

Before measurement. Separately compile the same public functions on
both releases. Use one pinned VM for both. Pass the records at runtime
and decode signed results, arrays and complete panic packets against
unbounded Python integers. Vary the number of statements in a promoted
chain including the cap and one beyond it, failure after a partial
update, initial balances and a prefix visible to the caller. Test small
batches and longer inputs independently of source-level setup costs.
Compare ordered reductions in while loops with the equivalent for
loops and keep their receipts separate. Inspect named IR, numeric
Sierra and the assembled words. No changes to the reference runner.

## Independent execution

Apple M4 Max, macOS 15.3.1, Rust 1.97.1, one Rayon thread, release
CLIs. The same 3,750 runtime cases per comparison include 812 exact
panic packets. Both compilers execute twice in ABBA order. Every run
matched, including prefix arrays and failures after intermediate
effects. The measurements exclude building the input array in Cairo.
No change to the VM, allowed libfuncs or resource accounting.

| Change | Module words | Steps reduced | Steps increased | Holes increased |
|---|---:|---:|---:|---:|
| Counter bounds, meridian to charges | 5,104 → 3,213 | 1,940 | 107 | 127 |
| Weighted sums, charges to weights | 3,213 → 3,179 | 888 | 0 | 666 |
| Iterator bounds, charges to rangefor | 6,237 → 4,139 | 2,162 | 119 | 127 |
| Iterator reads, rangefor to rangecursor | 4,139 → 3,939 | 3,510 | 0 | 0 |

The largest short-input penalty is nine steps, four checks and
1,180 gas. The coefficient pass can leave a record field unread,
adding up to 4,095 holes. The source shapes are deliberately selected
to test these transformations. Counts across passes overlap.

| 4,096 records | Steps | Range checks | Estimated gas |
|---|---:|---:|---:|
| While, net and volume, bound | 159,747 → 86,046 | 28,667 → 4,101 | 17,981,290 → 8,891,570 |
| While, 16 edits, bound | 462,788 → 131,098 | 135,137 → 4,099 | 55,738,290 → 13,396,630 |
| While, 16 edits, normalize | 131,098 → 69,673 | 4,099 → 4,099 | 13,396,630 → 7,254,130 |
| For, net and volume, bound | 184,334 → 110,633 | 32,764 → 8,198 | 20,726,780 → 11,637,060 |
| For, net and volume, cursor | 110,633 → 90,153 | 8,198 → 4,102 | 11,637,060 → 9,302,340 |

## Replay

Run `python3 rounds/batchcheck/review.py` from the challenge root for
host oracles, counter continuity and all four comparisons. Use
`run.py`, `normalize.py`, `iterator.py` and `cursor.py` from this
directory to inspect each separately. Pass `live` to run the stored
programs in the release runner at the control revision, or `capture`
in a fresh copy without the corresponding output folder to compile
both sides and record a new trial. Use clean locked release builds in
workspace at the names and pins in review.py. Retain the Cargo release
libraries for the VM link. The host comparison uses checked integers
and the precise panic encoding. The specific compiled recurrence
checks are in weightcheck. Neither validates arbitrary VM programs.
