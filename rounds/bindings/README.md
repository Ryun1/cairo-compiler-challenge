# Narrow the invalidation boundary of workspace membership

Pre-measurement plan. A client opening one file should not invalidate
every disk-backed source in the project. Give each exact managed disk
path its own Salsa binding to the current buffer. Keep ordered map
enumeration separate. Preserve non-disk inputs and unmanaged dependencies.
Check mixed whole snapshots, direct editor writes, bulk updates, closes,
reopens, key order, equal-length edits and on-disk fallbacks. Compare
against 43a8a5bdf on the client instrumented in rounds/snapshots.
Require byte-for-byte fresh outputs on local and cross-file edits. Reject
a speedup based only on bookkeeping if the full compilation does not benefit.

## Reject

11fe17d87 stays on the experimental branch. Against 43a8a5bdf on
the same machine and harness as [snapshots](../snapshots), median bulk
submission rose from 0.483 to 0.784 ms across four ABBA cycles. Eight
ABBA cycles of the full project reduced update work from 0.256 to
0.158 ms but total latency moved from 78.74 to 79.55 ms and process peak
RSS rose from 812.94 to 1,058.05 MB. The candidate was slower in seven
of eight cycles and used more peak memory in all eight.

All measured project outputs matched the earlier fresh builds. The design
also needs separate bindings per FilesGroupInput instance and a policy
for uninitialized overrides. The client measures only initialized
singleton inputs. Do not integrate or rely on this experiment for
correctness. Further lifecycle tests were dropped once the full-client
result failed the acceptance condition.

Use `python3 rounds/snapshots/review.py --bindings`. To reproduce,
use the same driver and instructions there, substituting snapshots and
bindings as the two trees, and a fresh directory.
