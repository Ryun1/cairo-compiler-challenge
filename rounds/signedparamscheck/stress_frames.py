"""Matched typed entries, adverse control cases and witness mutations."""

from collections import Counter
from itertools import product
from random import Random

from frames import Frame, oracle
from routing import require

# isort: split
from wide_vm import Invalid, P


def inputs(widths):
    limits = [1 << (w - 1) for w in widths]
    yield (7, 5, -13, 17)
    yield tuple(-v for v in limits)
    yield (-limits[0], -1, 1, 1)
    yield (limits[0] - 1, 1, -1, 1)
    yield (-limits[0], 1, 1, 1)
    yield (limits[0] - 1, 1, 1, 1)
    yield (-limits[0], -1, -1, -1)
    if widths[0] != widths[1]:
        # Force the very last sum to fail after all earlier differences
        # and add-backs have succeeded.
        t = limits[1]
        yield (-t, -t, -t, -t)
    yield from product(*[(-z, -1, 0, 1, z - 1) for z in limits])
    rng = Random(0xCA112)
    for _ in range(48):
        yield tuple(rng.randint(-z, z - 1) for z in limits)


def perturb(image, role, x, state, result, stats):
    require(Frame(image, role, x, P - 1).run() == result, "nonbinary condition")
    stats["nonbinary"] += 1
    for i, (_, kind) in enumerate(state.witnesses):
        if kind == "AllocSegment":
            continue
        for edit in {
            "DivMod": ("x", "y", "compensate"),
            "WideMul128": ("upper", "lower", "compensate"),
        }.get(kind, ("flip",)):
            try:
                Frame(image, role, x, P - 1, (i, edit)).run()
            except Invalid as err:
                require(
                    str(err) in ("failed RC", "inconsistent memory"),
                    "unrelated rejection",
                )
                stats["bad_" + kind] += 1
            else:
                raise ValueError("bad witness accepted")


def test_pair(a, b, role):
    stats = Counter()
    positions = set()
    labels = set()
    seen = set()
    sample = None
    for i, x in enumerate(inputs(a.blocks[role].widths)):
        pair = []
        for arm, image in zip("AB", (a, b), strict=True):
            expected, bits, index = oracle(image, role, x)
            state = Frame(image, role, x)
            got = state.run()
            require(
                got == expected and state.bits == bits,
                "result, payload, RC or decision",
            )
            if role in ("apply", "original"):
                require(
                    state.calls[0] == image.blocks[role].targets[0], "runtime target"
                )
            if i < 3 and image.blocks[role].rc:
                perturb(image, role, x, state, got, stats)
            pair.append((got, state))
            stats["rc_" + arm] += len(state.checks)
            stats["steps_" + arm] += state.steps
        (old, left), (new, right) = pair
        require(old[:2] == new[:2], "observable mismatch")
        if i == 0:
            sample = (left.steps, right.steps, len(left.checks), len(right.checks))
        if role != "apply" or not b.variant:
            require(
                old == new and left.steps == right.steps,
                "changed wide or excluded path",
            )
        elif b.kind == "half" and i == 1:
            require(
                new[0] == int.from_bytes(f"i{b.width}_add Overflow".encode(), "big")
                and index == len(b.mask["special"]),
                "missing last panic",
            )
        stats["pairs"] += 1
        stats["negative_cells"] += sum(v > P // 2 for v in new[1])
        seen.update(right.visited)
        if new[0] is not None:
            stats["panic"] += 1
            positions.add(index)
            labels.add(new[0])
    if role == "apply" and b.variant:
        f = b.blocks["special"]
        pcs = {pc for pc in b.code if f.start <= pc < f.end}
        stats["instructions"] += len(pcs)
        stats["visited"] += len(pcs & seen)
        if not b.partial:
            require(not labels and pcs <= seen, "uncovered pure path")
        elif b.kind == "half":
            require(positions == {len(b.mask["special"])}, "unexpected half panic")
        else:
            require(
                1 in positions and len(b.mask["special"]) in positions,
                "single-wide failure order",
            )
    if role != "apply":
        require(len(labels) == 5, "wide panic labels")
    return stats, sample, positions


def mutations(name, b, entries):
    from routing import Image

    stats = Counter()

    def edit(pc, new):
        words = b.words.copy()
        words[pc] = new
        return Image(name, dict(b.raw, words=words), entries, True)

    f = b.blocks["apply"]
    for reason, pc, new in [
        ("frame argument changed", f.start, b.words[f.start + 1]),
        (
            "Sierra and CASM call targets differ",
            f.calls[0] + 1,
            b.blocks["terms"].start - f.calls[0],
        ),
        ("non-entry call", f.calls[0] + 1, b.blocks["special"].start + 1 - f.calls[0]),
        (
            "panic dispatch",
            b.blocks["add Overflow"].start + 1,
            b.words[b.blocks["add Underflow"].start + 1],
        ),
    ]:
        try:
            edit(pc, new)
        except Invalid as err:
            require(str(err) == reason, "unrelated rejection")
            stats["structural_edits"] += 1
        else:
            raise ValueError("routing edit accepted")
    if not b.partial:
        f = b.blocks["special"]
        seed = (7, 5, -13, 17)
        expected = oracle(b, "apply", seed)[0]
        for pc, op in b.code.items():
            if f.start <= pc < f.end and op.flags == 18506:
                broken = edit(pc, b.words[pc] - (32 << 48))
                require(
                    Frame(broken, "apply", seed).run() != expected,
                    "lost product survived",
                )
                stats["lost_product"] += 1
        require(
            stats["lost_product"] == b.mask["special"].count("m"),
            "product mutation count",
        )
    return stats
