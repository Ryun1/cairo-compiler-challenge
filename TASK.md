# Research queue

The 100× objective belongs to a specified workload with a fixed correctness contract.
Start from the measured cost distribution and record a hypothesis before changing code.
[Round two](rounds/incremental/README.md) covers per-buffer revisions, unsigned conversion
elimination, field expression sharing and scalar translation validation. End-to-end Stwo
proving is deferred. Use VM and builtin counts as separate indicators of proof cost.

| Priority | Experiment | Primary metric | Guard and downstream check |
| --- | --- | --- | --- |
| 1 | Profile revision validation, raw reads and diagnostic collection separately | Reduce warm edit-to-diagnostics latency | Preserve source, diagnostics and locations after insertion, removal and override reversal. Confirm editor latency and Scarb rebuild behavior |
| 2 | Prove bounded integer simplifications and propagate range facts through joins | Gas and steps per checked operation | Establish soundness and completeness with arbitrary hints, compare generated CASM and reject changed bounds |
| 3 | Extend the common scalar eligibility policy to loop-invariant code motion | Instructions and memory traffic per transfer | Preserve panic, ownership, storage, syscall and event sequencing. Exercise ordinary Starknet contracts before promotion |
| 4 | Parallelize independent compiler work | Throughput, wall time, CPU and peak RSS at fixed input sizes | Require reproducible serial and parallel outputs, compare user-visible Scarb times, and profile synchronization |
| 5 | Make lowering aware of proving costs | VM steps, holes and builtin usage per accepted operation | Check emitted code, gas and failure paths. Reject transformations that exchange an unmeasured cost for fewer arithmetic expressions |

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
