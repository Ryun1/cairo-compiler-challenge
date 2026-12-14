# Branch merges in arithmetic

Before measurement. Test the branchsum proposal after c8dca1b63
using independently evaluated checked arithmetic. Generate 1,024
seeds of 64 tests. Mix signed and unsigned inputs across five
widths, true and false branches, permutations, distinct totals,
nested selection, partial identities, intermediate results,
observable first panic and repeated operands. Use deterministic
A/A then ABBA comparisons. Re-evaluate each case as Python
integers in source order, with signed underflow distinct from
overflow. Preserve per-case changes including adverse cases.
Check all seeds again offline using reconstructed input text.
