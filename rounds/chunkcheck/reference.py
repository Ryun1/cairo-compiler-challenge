"""Independent source arithmetic and schedule, without PCs, instruction templates or debug IDs."""

from machine import Outcome, P, U, W, require

OOG = int.from_bytes(b"Out of gas", "big")
A = (P - 1) // W


def overflow(bits):
    return int.from_bytes(f"u{bits}_add Overflow".encode(), "big")


def cast(t, v):
    """The canonical comparison outcome and all its RC cells."""
    if v < t:
        return True, (v,) if t == W else (v, v + W - t)
    if t == W:
        high, low = divmod(v, W)
        return False, (high, low, low + W - 1 if high == A else high + W - A)
    # Here the false branch divides v-t, bounded by p-t-1.
    top = (P - t) - (W - 2) * A
    x = min((v - t) // A, W - 2)
    y = v - t - x * A
    return False, (y, y + W - top, x)


def checked(terms, seed, bound):
    for i, x in enumerate(terms):
        seed += x
        if seed >= bound:
            return None, i + 1
    return seed, len(terms)


def predict(bits, out, k, terms, seed, gas):
    n = len(terms)
    t = 1 << out
    max_item = (1 << bits) - 1
    wide = t == W
    require(
        0 <= seed < t and all(0 <= x <= max_item for x in terms), "invalid typed input"
    )
    require(n < U and 0 <= gas < W and k in (1, 8, 16), "outside model")
    debits = []
    rc = []
    groups = []
    i = 0
    acc = seed

    def debit(d):
        nonlocal gas
        debits.append((d, gas, len(rc), i, n, acc))
        if gas < d:
            rc.append(gas + W - d)
            return False
        gas -= d
        rc.append(gas)
        return True

    def finish(panic=None):
        require(all(0 <= x < W for x in rc), "bad predicted RC")
        if panic != OOG:
            value, count = checked(terms, seed, t)
            require(
                count == i and (overflow(out) if value is None else None) == panic,
                "source mismatch",
            )
            require(value is None or value == acc, "different source result")
        return Outcome(
            "panic" if panic is not None else "ok",
            acc if panic is None else panic,
            gas,
            i,
            tuple(rc),
            tuple(debits),
            tuple(groups),
        )

    def one():
        nonlocal acc, i
        acc += terms[i]
        i += 1
        rc.append(acc + W - t if acc < t else acc - t)
        return acc < t

    if not debit(3890):
        return finish(OOG)
    if not n:
        gas += 4590
        return finish()
    if not one():
        return finish(overflow(out))
    rc.extend((n - 1, n - 1 + W - U))
    ok, cells = cast(t, acc + (n - 1) * max_item)
    rc.extend(cells)
    if not ok:
        cost = 1640 if wide else 1740
        while debit(cost):
            if i == n:
                gas += cost + 700
                return finish()
            if not one():
                return finish(overflow(out))
        return finish(OOG)

    gas += 1040 if wide else 670
    if k > 1:
        while debit(1440 + 200 * k):
            left = n - i
            groups.append((i, i + k, n, left >= k))
            if left < k:
                rc.append(k - 1 - left)
                gas += 200 * k
                break
            rc.append(left - k)
            acc += sum(terms[i : i + k])
            i += k
        else:
            return finish(OOG)

    while debit(1510 if wide else 1410):
        if i == n:
            ok, cells = cast(t, acc)
            require(ok, "impossible final rejection")
            rc.extend(cells)
            gas += 1940 if wide else 1570
            return finish()
        gas += 240 if wide else 140
        acc += terms[i]
        i += 1
    return finish(OOG)


def minimum(out, k, total):
    """Hot trace admission. Excludes wrapper gas outside this image."""
    require(total > 0, "requires first pop")
    wide = out == 128
    prefix = 3890 - (1040 if wide else 670)
    full, tail = divmod(total - 1, k) if k > 1 else (0, total - 1)
    scalar = 1270 * tail + (1510 if wide else 1410)
    if k == 1:
        return prefix + scalar
    chunk = 1440 + 200 * k
    return prefix + full * chunk + max(chunk, 1440 + scalar)
