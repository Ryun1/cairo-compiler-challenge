"""Cross-check repeated calls and link VM counters for matching compilers."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from run import run

MERIDIAN = ("meridian", "482fea4d1d22856919776b4846aa75bc0b1a82f9")
CHARGES = ("charges", "eeba8580cb17838990a788393f29deb5fb2f81d8")
RANGE = ("rangefor", "fca6bb064e78a9a06687e6a9bbff204e1942d78b")
CURSOR = ("rangecursor", "7c6cc792ad8e6376cd7b2fd8fdb0d2e966dc99dc")
WEIGHTS = ("weights", "fe1f47b902a1ff7b9b4000daf3b1551ba8abfd3f")


def check():
    if not __debug__:
        raise ValueError("Enable assertions")
    results = {}
    reference = None
    for name, kind, a, b in (
        ("counter", "counter", MERIDIAN, CHARGES),
        ("normalize", "counter", CHARGES, WEIGHTS),
        ("iterator", "iterator", CHARGES, RANGE),
        ("cursor", "iterator", RANGE, CURSOR),
    ):
        with redirect_stdout(StringIO()):
            rows = run(kind, a, b, "check", name)
        assert len(rows) == 3750 and sum("panic" in v for _, v, _, _ in rows) == 812
        outcomes = [(j["id"], v) for j, v, _, _ in rows]
        if reference is None:
            reference = outcomes
        assert reference == outcomes
        for i, revision in enumerate((a, b)):
            records = [row[i + 2] for row in rows]
            assert results.setdefault((kind, revision), records) == records
        print(name)
        for metric in ("steps", "gas", "range_check", "holes"):
            delta = [y[metric] - x[metric] for _, _, x, y in rows]
            print(metric, Counter((z > 0) - (z < 0) for z in delta), min(delta), max(delta))


if __name__ == "__main__":
    check()
