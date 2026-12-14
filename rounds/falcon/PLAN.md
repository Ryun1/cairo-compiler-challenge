# Falcon-512 verification round: plan

Status: proposed, before any run. Owner: TBD. Reviewer: TBD.

## Question

How much cheaper can compiler changes alone make Falcon-512 signature verification,
with the verifier source unchanged, and what does that do to its cost relative to ECDSA?
SHRiNCS validation fell from 3,125,359 to 1,494,011 steps (SHA-256) and from 462,057
to 376,841 (BLAKE2s) in [the pipeline round](../pipeline/README.md). This round asks
the same question for Falcon.

## Tracks

Two tracks share one harness and are scored separately. Neither may change the verifier.

| Track | Hash-to-point | OZ entries (L2 gas / steps, Scarb 2.18, not yet re-measured on our pin) |
| --- | --- | --- |
| `blake` | BLAKE2s XOF, non-standard | verify 12,809,640 / 104,854; hint-free verify 23,005,760 / 205,781 |
| `shake` | SHAKE-256, FIPS 206 draft | verify 50,163,668 / 312,892; hint-free verify 60,359,788 / 413,819 |
| control | ECDSA-STARK | verify 30,855 / 152 |

The BLAKE2s variant does not conform to FIPS 206 and needs cryptographic review before
any mainnet use. This round makes no claims about the security of either variant.

## Fixed workload

- Source: [OpenZeppelin/cairo-pq-verifiers](https://github.com/OpenZeppelin/cairo-pq-verifiers)
  at `bece5c07eeea5784e570c01108ec000d2d04ae40`: `crates/falcon_512/src` (verifier, hashing,
  packing, zq and fixtures), `crates/ntt/src` and `crates/ecdsa_stark/src`.
- Materialize these files from the pin by git object, as [signature.py](../flow/signature.py)
  does for Jezero, and record each file's digest. Any byte change to verifier source
  rejects the run.
- The harness only adds test entry points under this round. They call the verifier on
  the pinned fixtures; they do not reimplement or wrap it.
- Each track measures two entry points: the hinted verify (primary score) and the
  hint-free verify (secondary). Poseidon is out of scope.

## Correctness gate (before any score)

For each track and entry point, both arms must produce identical outcomes on:

1. the pinned valid fixture (accept);
2. one flipped bit in the signature, salt, message and public key (reject each);
3. an out-of-range coefficient, a wrong signature length and a hint inconsistent with s1
   on the hinted path (reject or the exact baseline panic);
4. a signature from the other track's hash (reject).

Any result or panic payload that differs from the baseline disqualifies the run. Rewrites
of Z_q arithmetic or the NTT need a Lean proof following [the proof round](../proof/README.md),
plus exact CASM template acceptance.

## Score and reporting

- Primary: cairo-test runner gas estimate for hinted verify, per track, ABBA,
  3% noise floor from `challenge.json`, with a repeat.
- Reported separately, never merged: steps, memory holes, range checks and other
  builtins, plus the Sierra and CASM sizes of the verifier.
- Headline: Falcon:ECDSA ratio in gas and in steps, per track, baseline and candidate.
- Guards: ECDSA verify must not regress. The existing SHRiNCS, corelib and
  application suites are re-run and every regression is listed.
- No tx/s, network fee or proving time claims come from these counters.

## Throughput (separate, after the round)

Falcon tx/s and ECDSA tx/s are measured end to end, not inferred from gas: the same
load against a Perseverance devnet with Falcon and with ECDSA accounts, on a named
configuration and build. Report it as a measurement of that configuration, not of mainnet.

## Steps

1. Port check: build the pinned sources with the challenge's Cairo base and cairo-test,
   with no edits. Open risks: they target Cairo/Scarb 2.18 and depend on the registry
   crate `corelib_imports` 0.1.2 and on `snforge_std` (tests only). If they do not build
   unmodified, stop and decide here; patching the verifier is not allowed.
2. Write `rounds/falcon/falcon.py` (materialize, run, review) and its reject vectors,
   reusing `rounds/flow/measure.py`. Add an independent check in `tests/`.
3. Record the same-build control for both tracks and ECDSA. Publish the baseline costs
   and the cost distribution (hash-to-point, decompression, NTT, norm check).
4. Open the round: one hypothesis per submission, per [CONTRIBUTING](../../CONTRIBUTING.md).
