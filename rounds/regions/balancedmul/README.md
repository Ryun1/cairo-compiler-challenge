# Costing uneven arithmetic paths

## Before implementation

Treat guardedmul a5dac2bae as a research baseline. Its local
256-position vault saves checks and steps but incurs 142 cells
of branch alignment and repeated worst-case gas charges. Compare
against the initial 327cadb77 and unconditional dd20f46a1, and
retain adverse high-limb paths and class sizes. Preserve exactly
the same operand guard, ordering, arithmetic and witnesses.

Test whether explicitly revoking AP tracking at the fast-arm
entry avoids forced alignment at convergence. Also investigate a
fast-arm gas redeposit only when gas accounting is enabled, using
existing operations. Reject for default use if this changes a
caller-visible ABI, an existing gas obligation or an input failure.
Do not change the VM, gas schedule, Sierra or corelib. Require a
separate target capability for every new instruction. Inspect
the produced class and repeat all ordinary, boundary and broad
controls before recommending a configuration.
