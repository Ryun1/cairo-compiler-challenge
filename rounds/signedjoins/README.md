# Range evidence through signed branches

Before measuring. The first signed implementation loses typed witnesses
when a variable is assigned from multiple branches, even if all are
safe. Generalize the existing delayed join mechanism to both signed
and unsigned operands, so demands, CFG checks and materialization
use one implementation. Record the least interval covering all
incoming signed values. Reject incomplete edges, noncanonical casts,
back edges, and unknown values. Do not change any predecessor when
the narrower result is not demanded.

Compare multiple depths of joins, signed selection in record processing,
typed quantities, signed literals, negative endpoints, cancellation
after an overflowing operation, many-arm matches and use by more than
one observer. Include existing unsigned, core and application controls,
exact payloads and target toggles. Keep any code-size or runtime losses.

## Result

Compare 50cf47d0d with 96339fde8 on Apple M4 Max macOS 15.3.1,
single Rayon thread. The A/A control was unchanged and both ABBA
rounds agreed on all counters. Among 185 new tests, 177 lowered steps,
gas and range checks, eight were unchanged. No increases. Over 96 rows
with mixed selection, the run including construction and assertion went
from 3,881 to 3,496 steps, 479 to 287 range checks, and 421,530 to
369,590 estimated gas. The signed regression suite improved on all
eight original branch examples. Remaining 310 cases, 146 application
and 738 core controls were unchanged. This is an isolated increment,
not a comparison with an upstream release.

Run `python3 rounds/signed/review.py --joins`. To recapture, pass new
paths and `--baseline signed --candidate signedjoins` to fixtures.py
here and in rounds/signed, rounds/language/examples.py with
`--application`, and rounds/flow/core.py. Set both to signed for
control. The two Lean lemmas cover the inclusion and minimality
of the hull. Applicability of the Rust control-flow checks, cost
and branch completeness in arbitrary programs require separate review.
124 Rust tests, scoped Clippy and formatting passed.
