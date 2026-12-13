"""Structured charge sequences used by both assembly and integer checks."""

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "differencecheck"
sys.path.insert(0, str(BASE))
from examples import WIDTHS, Example


def examples():
    out = {}
    for opening in WIDTHS:
        for amount in WIDTHS:
            n = 2 if opening <= amount else 3
            out[f"u{opening}_u{amount}"] = Example(
                (opening,) + (amount,) * n, tuple(range(1, n + 1))
            )
    out.update(
        triple=Example((128, 128, 128, 128), (1, 2, 3)),
        first=Example((128, 128, 16, 8), (1, 2, 3)),
        middle=Example((128, 16, 128, 8), (1, 2, 3)),
        last=Example((128, 16, 8, 128), (1, 2, 3)),
        duplicate=Example((8, 128), (1, 1, 1)),
        wide_reuse=Example((128, 128, 16), (1, 2, 1), prepared=True),
        shuffled=Example((128, 8, 16, 32, 64), (4, 2, 1, 3)),
        repeated=Example((128, 64, 8), (1, 2, 1, 2, 1), prepared=True),
        long=Example((128, 64), (1,) * 256),
        alias=Example((128, 128, 128), (1, 0, 2), control=True),
        one=Example((128, 64), (1,), control=True),
        four_full=Example((128, 128, 128, 128, 128), (1, 2, 3, 4), control=True),
    )
    return out


def subtotal(ex):
    return all(ex.widths[i] < 128 for i in ex.charges)


def split(ex):
    return 0 not in ex.charges and len(ex.charges) >= 3
