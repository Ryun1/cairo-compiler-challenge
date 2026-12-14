# Check deployed multiplication from words through all four limbs

Plan before measurements. The [mixed-radix benchmark](../regions/mixedmul)
already proves a numeric relation between ideal arithmetic columns and the
full-width product. Independently constrain all instructions, witnesses,
AP/FP slots, range-check cells and limb ordering for the actual emitted
Vault class multiplication helper. Check typed inputs, maximal factors,
both cross-term signs of carry propagation, division alias attacks and
observation of all four outputs. Keep the proofs of source-to-word wiring
and arithmetic distinct. Verify that a real selector can reach the helper
through encoded relative calls. Record any gaps and unsuccessful checks.

Limit the claim to the captured helper, the stated ABI, and modeled
opcode and builtin semantics. Do not assume a proof of caller semantics,
class generation, VM implementation or full transaction correctness.
No new performance claim.
