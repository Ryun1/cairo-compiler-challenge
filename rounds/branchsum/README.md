# Arithmetic identities across joins

Before measurement. Compare to c8dca1b63. Ordinary Cairo often
partitions an amount differently on each branch and later recombines
or adjusts both parts. The existing exact linear witness pass treats
each merged argument as a fresh atom. Preserve correlations by
translating the entire demanded expression across parallel arguments
simultaneously. Admit a witness only when all reachable incoming
edges agree on its mathematical value. Handle permuted outputs,
branch-varying totals and distinct success expressions. Use bounded
work and exact checked coefficients. Limit this to acyclic SSA and
the success edges of checked arithmetic. Reject mixed predecessors,
missing bindings, partial agreement and witnesses out of scope.
Preserve arbitrary preceding effects, including checks that can
fail. No new runtime instructions or VM changes.

Test signed and unsigned values at all widths including returns,
panics, overflows, intermediate observations, distinct but equally
typed inputs, nested merges, branch-local names and transactions
over arrays. Check same-input A/A, repeated ABBA, VM results against
independent arithmetic, expected failures, generated code, ordinary
core and applications. Check soundness of the simultaneous substitution
rule in Lean. Look for regressions in resource usage and compile work.
