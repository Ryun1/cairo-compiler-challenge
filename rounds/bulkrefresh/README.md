# Incremental reuse through the existing override setter

Before measurement. The recommended managed snapshot path currently
takes a different method call. Test a general implementation of the
default FilesGroupInput.set_file_overrides(...).to(Some(map)) setter
by reusing the managed snapshot reconciliation. Preserve the old
ordered return map, exact file identities, values, visibility of
closed and reopened files, diagnostics, and validation of untracked
disk inputs. A caller-specified durability or clearing the snapshot
must still do a full replacement. The existing semantic content rule
uses string equality, independent of Arc identity. Verify mixed
direct edits and explicit durability changes with retained inputs.

Compare the pinned upstream 5972a12ed and the current 077c9d25b with
the new implementation following the test-only 9e3ad2090 correction.
Use the same existing API and the same client for all three.
Compare fresh references, repeated file changes, unrelated open/close,
reorder and edits to imported dependencies, with exact artifact
hashes within each arm. Validate diagnostic outcomes separately.
Preserve negative results in time, cold starts and peak memory and
compare to the managed path. Repeat on the same machine with
balanced ordering. Use a separate A/A noise control. No expectation
of faster single-shot compilation. Refuse the change if observable
behavior differs from a fresh database for the same source inputs.

The first upstream control exposed a setup difference. The upstream
checkout has 214 source buffers and the current managed snapshot
benchmark requires 215. The fork adds a corelib join module and
changes byte-array helpers. Keep the existing 215-entry invariant.
For the timing study fix both the buffer scan and corelib discovery
to the same zenith corelib on all arms, including upstream Rust.
The contract project and common client files are identical. This
compares the compilers on a shared library source. Check the
separate diagnostic sequence using each release's own corelib.

## Result and decision

Preserve 08172dc4a separately. Its first edit and memory regressions
rule it out for general integration. The explicit managed reference
shows the same effect. On Apple M4 Max with macOS 15.3.1, Rust 1.97.1
and a single Rayon thread, eight balanced seeds used the same 215
buffers and the same source client in the first three arms. Times
are medians of within-seed paired observations, in milliseconds.
The host was busy. Timings here describe this experiment.

| Operation | Upstream | 077c9d25b | 08172dc4a | Explicit managed call |
|---|---:|---:|---:|---:|
| First body edit | 94.6 | 91.8 | 449.7 | 475.8 |
| Body plus dependency | 92.1 | 91.2 | 104.9 | 106.6 |
| Later dependency edit | 87.6 | 87.8 | 34.1 | 34.3 |
| Warm median | 87.6 | 87.4 | 35.0 | 35.1 |
| All eleven warm states | 971.8 | 966.8 | 876.0 | 908.5 |
| Entire session | 2096.1 | 2092.8 | 1972.8 | 2016.1 |
| Peak RSS in MiB | 657.1 | 658.6 | 776.0 | 776.4 |

First edits and peak memory regressed on all eight seeds. The
same-code warm control measured 90.0 and 88.1 ms. Each warm result
agreed with its fresh reference. Diagnostics and artifact hashes
matched across all three releases for 120 native states, including
78 invalid ones. The native count increases by exactly one on every
state because of the additional corelib file. The replay requires
that precise count difference and compares the full remaining
rows. No outcome is filtered by latency.

Run `python3 rounds/bulkrefresh/verify.py` to recheck the receipts.
The compiler passed 305 locked release library tests, rust_fmt and
scoped Clippy. See recompile/Index.lean for the shared lookup model.
The ordered-map and database implementation is still tested Rust.
