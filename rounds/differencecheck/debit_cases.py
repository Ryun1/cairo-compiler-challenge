"""Differential testing with targeted field residues and exact RC observations."""

import random
from collections import Counter
from itertools import product

from evaluate import Debit, Image, Invalid, P, W, model, require


def inputs(ex):
    sizes = [(1 << w) - 1 for w in ex.widths]
    zero = [0] * len(sizes)
    vectors = {tuple(sizes), tuple(zero), (sizes[0], *zero[1:]), (0, *sizes[1:])}
    for i in range(1, len(sizes)):
        amounts = zero.copy()
        for v in (1, 2, sizes[i]):
            amounts[i] = v
            owed = sum(amounts[j] for j in ex.charges)
            for x in (0, sizes[0], owed - 1, owed, owed + 1):
                if 0 <= x <= sizes[0]:
                    vectors.add((x, *amounts[1:]))
    # Small inputs exercise each possible first failed prefix, including
    # an exact zero at the last successful prefix.
    for payments in product((0, 1), repeat=len(sizes) - 1):
        for balance in range(min(8, len(ex.charges) + 1)):
            vectors.add((balance, *payments))
    if 128 in ex.widths[1:]:
        # Exercise differences immediately above and below each limb.
        for boundary in (0, W, 2 * W, 3 * W, 255 * W):
            for delta in (-1, 0, 1, 2):
                debt = boundary + delta
                if debt < 0:
                    continue
                amounts = zero.copy()
                left = debt
                for i, multiplicity in Counter(ex.charges).items():
                    if i == 0 or left <= 0:
                        continue
                    x = min(sizes[i], (left + multiplicity - 1) // multiplicity)
                    amounts[i] = x
                    left -= x * multiplicity
                if -sizes[0] <= left <= 0:
                    vectors.add((-left, *amounts[1:]))
        if len(ex.charges) == 256:
            # This source repeats a single RHS. All 256 failure indices
            # are representable using only a charge of one.
            vectors.update((i, 1) for i in range(257))
    rng = random.Random(37 * len(sizes) + sum(ex.widths))
    for _ in range(32):
        values = [rng.randint(0, x) for x in sizes]
        vectors.add(tuple(values))
        values = [
            min(x, rng.randint(0, max(1, sizes[0] // len(ex.charges)))) for x in sizes
        ]
        vectors.add(tuple(values))
    return sorted(vectors)


def differential(ex, left, right):
    old, new = Image(left), Image(right)
    n = len(ex.charges)
    stats = Counter()
    residues = set()
    failures = set()
    covered = set()
    rejected = set()
    for index, x in enumerate(inputs(ex)):
        expected = model(ex, x, False)
        prior = Debit(old, x, n)
        require(prior.run() == expected, "reference CASM or RC")
        final = model(ex, x, not ex.control)
        require(expected[0] == final[0], "abstract disagreement")
        candidate = Debit(new, x, n)
        require(candidate.run() == final, "candidate CASM or RC")
        stats["pairs"] += 1
        stats["rc_before"] += len(expected[1])
        stats["rc_after"] += len(final[1])
        covered.update(candidate.visited)
        if expected[0] is None:
            failures.add(len(expected[1]))
            residues.add((x[0] - sum(x[i] for i in ex.charges)) % P)
            stats["panic"] += 1
        else:
            stats["ok"] += 1
        if ex.control:
            continue
        if index < 8 or index % 9 == 0:
            for flag in (2, P - 1):
                require(
                    Debit(new, x, n, truth=flag).run() == final,
                    "arbitrary nonzero flag",
                )
                stats["nonbinary"] += 1
            for j, (_, kind) in enumerate(candidate.witnesses):
                if kind == "AllocSegment":
                    continue
                edits = ["flip"] if kind == "TestLessThan" else ["x", "y", "compensate"]
                for edit in edits:
                    bad = Debit(new, x, n, fault=(j, edit))
                    try:
                        bad.run()
                    except Invalid as error:
                        rejected.update(bad.visited)
                        require(
                            str(error) in ("failed RC", "inconsistent memory"),
                            "not a constraint rejection",
                        )
                        stats["bad_" + edit] += 1
                    else:
                        raise ValueError("invalid witness accepted")
    require(stats["ok"] > 0 and stats["panic"] > 0, "one-sided fixture")
    require({P - 1, P - 2} <= residues, "missing maximum residue")
    if not ex.control:
        require(
            set(new.code) - covered == {n + 20} and n + 20 in rejected,
            "all instructions except the zero-quotient trap require a normal witness",
        )
        require(
            stats["rc_after"] == stats["ok"] + 3 * stats["panic"],
            "changed pricing shape",
        )
        if len(set(ex.charges)) == n or n == 256:
            require(failures == set(range(1, n + 1)), "missing prefix")
        if max(ex.widths[1:]) == 128:
            require({P - W + 1} <= residues, "missing limb endpoint")
    stats["prefixes"] = len(failures)
    stats["negative_values"] = len(residues)
    stats["sites"] = len(covered)
    stats["instructions"] = len(new.code)
    return stats
