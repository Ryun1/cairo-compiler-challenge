"""Independent reference for observable controls and net quote batches."""

from itertools import product

M = (1 << 64) - 1
SUB = "u64_sub Overflow"


def entry(name, index, args, value):
    return {
        "module": "observed",
        "method": name,
        "id": f"{name}.{index}",
        "args": args,
        "expect": {"panic": [int.from_bytes(value.encode(), "big")]}
        if isinstance(value, str)
        else {"ok": value},
    }


def controls():
    points = [0, 1, 2, 3, 42, M // 2, M - 1, M]
    for i, (a, b, c) in enumerate(product(points, repeat=3)):
        x, y = a - c, b - c
        for name, out in (
            ("record", [a, x, y] if x == y else [a, y]),
            ("shared", [int(a != b), x]),
            ("redirect", c if x == y else x),
            ("effect", ("note" if x == 1 else [x, y]) if x == y else [y]),
            ("nominal", 42 if x == y else y),
        ):
            yield entry(name, i, [a, b, c], SUB if min(x, y) < 0 else out)
        for j, d in enumerate(points):
            first = a - c
            second = b - d
            value = (
                SUB
                if min(first, second) < 0
                else "ambiguous"
                if first == second and a != b
                else [first, second]
            )
            yield entry("independent", f"{i}.{j}", [a, b, c, d], value)


def quotes():
    for n in [0, 1, 8, 32, 128, 256, 512, 1024]:
        ties = [[M - j, M - j, j] for j in range(n)]
        lower = [[2 * j, 2 * j + 1, j] for j in range(n)]
        mixed = [[k, k + (j % 3), j] for j in range(n) for k in [j + (37 * j) % 127]]
        for key, rows in (
            ("tied", ties),
            ("lower", lower),
            ("mixed", mixed),
            ("first", mixed + [[0, M, 1]]),
            ("second", mixed + [[M, 0, 1]]),
        ):
            result = [[a - c, b - c] for a, b, c in rows]
            value = SUB if any(min(pair) < 0 for pair in result) else result
            yield entry("net", f"{key}{n}", [rows], value)
