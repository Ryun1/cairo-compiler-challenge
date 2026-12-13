# First review — bounded division and Join

**Disposition — hold for review.** Both comparisons found two additional queries in
each edit scenario. The change includes an extra corelib module and a backend
specialization. Isolate those contributions before attributing the query increase.
The query count alone does not establish increased editor latency.

- Control A — Cairo 5972a12ede7ef3e197da187f10c5ff20ca47278b.
- Candidate B — Cairo fd1dc693e789bd136c11c3d5d8c9dedfca5fd194, including the fork research notes.
- Pinned consumer — Scarb 5452a2aff80adeab1200ab3a5bc2d0c14a18f781 with 35 local Cairo crates resolved for each arm.
- Apple M4 Max, 14 logical cores, arm64 macOS 15.3.1. Standalone compiler release builds
  used Rust 1.97.1, Scarb used Rust 1.100.0. Lean 4.36.0 checked the arithmetic model.
- [Control](control.json) · [First comparison](comparison-1.json) · [Second comparison](comparison-2.json)

Each comparison produced these same A, B, B, A results.

| Metric | A | B | B | A |
| --- | ---: | ---: | ---: | ---: |
| Division chain steps | 9,240 | 8,728 | 8,728 | 9,240 |
| Division chain test gas | 1,031,420 | 980,220 | 980,220 | 1,031,420 |
| BLAKE2s chain steps | 3,167 | 3,167 | 3,167 | 3,167 |
| Transfer batch steps | 6,009 | 6,009 | 6,009 | 6,009 |
| Contract comment queries | 3,234 | 3,236 | 3,236 | 3,234 |
| Plain comment queries | 3,214 | 3,216 | 3,216 | 3,214 |
| Structural insertion at top | 2,713 | 2,715 | 2,715 | 2,713 |
| Structural insertion at end | 1,910 | 1,912 | 1,912 | 1,910 |
| Edited Scarb CASM text bytes, one and four threads | 9,484 | 9,441 | 9,441 | 9,484 |
| Edited Scarb Sierra JSON bytes, one and four threads | 90,189 | 89,762 | 89,762 | 90,189 |

Scarb fresh, repeat and edit timings showed no repeatable gain above the control screen.
The untouched consumer emitted identical CASM. After adding the division module the
artifact changed across arms. Within each arm the clean and incremental results agreed
at both thread counts. Raw Sierra JSON can use different numeric declaration IDs.
Standalone hash and transfer Sierra text hashes differed across arms with identical CASM.

## Reproduction

From the challenge root, run the following command. The expected status is 1 because
the gate flags the repeated query increases.

```sh
python3 challenge.py qualify receipts/control.json receipts/comparison-1.json receipts/comparison-2.json
```

The compiler-only capture omitted research/ and reconstructed tree
7b040af2a3c6d6b0c78652ecfbfa3e1db015a63c, identical to the implementation commit
80fb71bc1eea51bac9332d23b4740b8ba6389fa9. Its full-index patch SHA-256 is
88c63c305ec8651ce48707542cac933e85d11d3202cbce9a0d2386efabc1f4fb.
The patch passed git apply --check on the pinned baseline. The review remains local.
