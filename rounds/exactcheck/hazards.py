"""Deliberately corrupt the ordered key, operand identity, path and one-corner guard."""

from callers import outcomes
from study import OUTPUT, capture, require, validate

# isort: split
from execute import Call, Root
from replay_deals import encode
from scenarios import WIDTHS


def edit(p, kind, w):
    root = Root(p)
    bad = p["words"].copy()
    if kind == "ordered":
        # Treat x-y and y-x as if they were commutative.
        a, b = (pc for pc, op in root.code.items() if op.flags == 18473)
        bad[b] = bad[a]
    elif kind == "rebind":
        # Reuse x*y after the name x is bound to u.
        xy = next(
            pc
            for pc, op in root.code.items()
            if (op.flags, op.lhs, op.rhs) == (18506, -7, -6)
        )
        uy = next(
            pc
            for pc, op in root.code.items()
            if (op.flags, op.lhs, op.rhs) == (18506, -5, -6)
        )
        bad[uy] = bad[xy]
    elif kind == "sibling":
        # Redirect true to the sibling, without changing false.
        (pc,) = (pc for pc, op in root.code.items() if op.flags == 519)
        bad[pc + 1] = 2
    else:
        require(kind == "corner", "unexpected edit")
        # Erasing an unused overflow test loses a panic at one corner.
        bound = 1 << (w - 1)
        pc = next(pc for pc, op in root.code.items() if op.imm == bound)
        bad[pc + 1] = bound + 1
    return Root(dict(p, words=bad))


def verify(images):
    count = 0
    for w in WIDTHS:
        for kind in ("ordered", "rebind", "sibling", "corner"):
            k = f"{kind}_{w}"
            raw = images[k]
            orig = Root(raw)
            mutant = edit(raw, kind, w)
            factors = (-(1 << (w // 2 - 1)),) * 4 if kind == "corner" else (3, 7, -9, 5)
            for side in (0, 1):
                row = (0, *factors, side)
                want = encode(outcomes(kind, w, row))
                require(Call(orig, row).run() == want, "broken original " + k)
                match = Call(mutant, row).run() == want
                require(
                    match == (kind == "sibling" and not side),
                    "unobserved corruption " + k,
                )
            count += 1
    print(count, "edits rejected")


if __name__ == "__main__":
    d = capture.read(OUTPUT)
    validate(d)
    verify(d["programs"]["B"])
