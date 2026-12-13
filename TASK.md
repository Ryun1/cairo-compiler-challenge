# Research queue

The 100× objective belongs to a specified workload with a fixed correctness contract.
Start from the measured cost distribution and record a hypothesis before changing code.

| Priority | Experiment | Primary metric | Guard and downstream check |
| --- | --- | --- | --- |
| 1 | Track editor overrides per file in cairo-lang-filesystem | Reduce redundant file_content queries 100× on comment edits | Preserve source, diagnostics and locations after insertion, removal and override reversal. Confirm editor latency and Scarb rebuild behavior |
| 2 | Prove bounded integer simplifications and propagate range facts through joins | Gas and steps per checked operation | Establish soundness and completeness with arbitrary hints, compare generated CASM and reject changed bounds |
| 3 | Share effect analysis between statement reordering and common-subexpression elimination | Instructions and memory traffic per transfer | Preserve panic, ownership, storage, syscall and event sequencing. Exercise ordinary Starknet contracts before promotion |
| 4 | Parallelize independent compiler work | Throughput, wall time, CPU and peak RSS at fixed input sizes | Require reproducible serial and parallel outputs, compare user-visible Scarb times, and profile synchronization |
| 5 | Make lowering aware of proving costs | Time and peak memory to a verified proof | Pin VM, prover, verifier, public statement and security parameters. Count padded trace rows and lookups. Require independent verification |

## Extending the benchmark set

Next add a large multi-package consumer, generated size-scaling cases, representative
Starknet classes, an end-to-end Jezero account validator, and historical Sierra replay.
Add cold and warm diagnostics with identical source edits before claiming editor latency
gains. For hardware work record thread affinity, host and accelerator models and power
settings. Compare like machines. Keep proof generation and independent verification
separate from compilation and VM counters.

## Round record

Record the implementation owner, pin, hypothesis, metric, expected failure modes, formal
obligation, reproduction commands and changed source paths. Include the control, both
comparisons, all regressions, reviewer disposition and upstream adoption status. A benchmark
or model revision starts a new series.
