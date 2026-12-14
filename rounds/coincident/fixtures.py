"""Cases distinguishing value, failure and effect identities under join substitutions."""

from itertools import product

MAX = (1 << 64) - 1


def call(module, method, label, args, value):
    if isinstance(value, str):
        answer = {"panic": [int.from_bytes(value.encode("ascii"), "big")]}
    else:
        answer = {"ok": value}
    return {
        "module": module,
        "method": method,
        "id": f"{method}.{label}",
        "args": args,
        "expect": answer,
    }


def cases():
    boundaries = (0, 1, 2, MAX // 2, MAX - 1, MAX)
    for j, (a, b) in enumerate(product(boundaries, repeat=2)):
        for name, expected in {
            "unchanged": [a, b],
            "swapped": sorted([a, b]),
            "identical": [a, b],
            "variant": a if a == b else None,
            "different": int(a < b),
            "live": (a - b) & MAX,
            "logged": [[min(a, b), a], a],
            "priority": [[b, a], b],
            "route": "below" if a < b else "equal" if a == b else a,
        }.items():
            yield call("observables", name, j, [a, b], expected)
    for j, (a, b, c, d) in enumerate(product(boundaries, repeat=4)):
        # Preserve addition before subtraction even if both would fault.
        expected = (
            "u64_add Overflow"
            if a + b > MAX
            else "u64_sub Overflow"
            if c < d
            else [a, c]
        )
        yield call("observables", "eager", j, [a, b, c, d], expected)


def fees():
    rows = {
        "empty": [],
        "left": [[MAX, 0, 1]],
        "right": [[0, MAX, 1]],
        "both": [[MAX, MAX, 1]],
        "edge": [[0, 0, MAX], [0, MAX, 0], [MAX, 0, 0]],
    }
    for n in (1, 8, 32, 128, 256, 512, 1024):
        rows["tie" + str(n)] = [[j, j, 11] for j in range(n)]
        rows["lower" + str(n)] = [[j, j + 1, 11] for j in range(n)]
        rows["higher" + str(n)] = [[j + 1, j, 11] for j in range(n)]
        prices = [[(29 * j) % 127, (j + 1) % 91, j % 7] for j in range(n)]
        rows["mixed" + str(n)] = prices
        rows["fault" + str(n)] = prices + [[0, MAX, 1]]
    for key, book in rows.items():
        prices = [[a + fee, b + fee] for a, b, fee in book]
        expected = (
            "u64_add Overflow" if any(max(pair) > MAX for pair in prices) else prices
        )
        yield call("fees", "quotes", key, [book], expected)
