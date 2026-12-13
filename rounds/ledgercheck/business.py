"""Host oracle for source-level signed arithmetic and deliberate early exits."""

import itertools
import random


class Halt(Exception):
    pass


def expected(deal, w, row):
    b, x, y, u, v, r, s, t, q, flag = row
    h = 1 << (w - 1)
    logs = []
    direction = 1 if deal.incoming else -1

    def apply(a, sign, b):
        z = a + sign * b
        if z < -h or z >= h:
            op = "add" if sign == 1 else "sub"
            msg = "Underflow" if z < -h else "Overflow"
            raise Halt(f"i{w}_{op} {msg}")
        return z

    def stream(base, sign, *values):
        for value in values:
            base = apply(base, sign, value)
        return base

    def settle():
        k = deal.kind
        if k in ("posted", "overdraw", "mark", "observed", "wrap"):
            net = stream(b, direction, r, s, t, q)
            if k == "posted":
                return apply(net, -direction, r), x + y, net
            if k == "overdraw":
                undone = stream(net, -direction, q, t, s, r)
                return undone, apply(undone, -direction, -1), b
            if k == "mark":
                # For signed half-width products, the difference always fits.
                return apply(net, direction, x * y - u * v), x * u - y * v, x * y
            if k == "observed":
                if net == 0:
                    raise Halt("settled")
                return stream(net, direction, r, s), x - u, net
            exact = net - direction
            return (exact + h) % (2 * h) - h, int(not -h <= exact < h), net
        if k == "adjust":
            first = apply(b, direction, r)
            second = apply(first, direction if flag else -direction, s)
            return second, stream(second, direction, t, q), first
        if k == "net":
            change = (x * y - u * v) if flag else (x * u - y * v)
            left = apply(b, 1, change)
            right = apply(b, 1, x * y)
            return apply(left, -1, right), left, stream(right, direction, s, t)
        if k in ("cross", "priced"):
            left = apply(b, 1, x * y)
            right = apply(b, 1 if k == "priced" else -1, u * v)
            delta = apply(left, -1, right)
            if k == "cross":
                return delta, left, right
            return delta, stream(delta, direction, q, s), left
        left = apply(b, 1, x)
        if k == "log":
            logs.append((left,))
        if k == "locked" and flag:
            raise Halt("locked")
        right = apply(b, -1 if k == "recover" else 1, y)
        delta = apply(left, -1, right)
        if k == "recover":
            return delta, apply(left, -1, delta), stream(right, direction, r, q)
        if k == "locked":
            return delta, stream(right, direction, r, s), left
        if k == "difference":
            return delta, stream(right, direction, r, t), left
        if k == "log":
            return delta, stream(right, direction, t, s), left
        raise ValueError(k)

    try:
        return None, (*settle(), deal.seal), tuple(logs)
    except Halt as error:
        return str(error), (), tuple(logs)


def samples(w):
    h = 1 << (w - 1)
    n = 1 << (w // 2 - 1)
    m = 2 * n - 1
    factors = [
        (0, 0, 0, 0),
        (3, 7, -9, 5),
        (-n,) * 4,
        (n - 1,) * 4,
        (-n, n - 1, -n, -n),
        (n - 1, -n, n - 1, n - 1),
        (1, -1, -1, 1),
        (-1, 1, 1, -1),
    ]
    payments = [(0,) * 4, (1,) * 4, (m,) * 4, (0, m, 0, 1)]
    bases = (-h, 1 - h, -4, 0, 4, h - 2, h - 1)
    yield (100, 3, 7, -9, 5, 2, 3, 5, 7, 1)
    for b, terms, amounts, flag in itertools.product(bases, factors, payments, (0, 1)):
        yield (b, *terms, *amounts, flag)
    for sign, limit in ((1, h - 1), (-1, -h)):
        for j in range(5):
            for step in (1, m):
                yield (limit - j * sign * step, 1, -1, -1, 1, *([step] * 4), j % 2)
        for j in range(4):
            yield (limit, -1, 1, -1, 1, *(int(i == j) for i in range(4)), 0)
    rng = random.Random(0xDAF710 + w)
    for _ in range(72):
        terms = [rng.randrange(-n, n) for _ in range(4)]
        amounts = [rng.randrange(m + 1) for _ in range(4)]
        for flag in (0, 1):
            yield (rng.randrange(-h, h), *terms, *amounts, flag)
            yield (rng.randrange(-m, m), *terms, *amounts, flag)
