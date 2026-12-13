"""Independent finite source model including early failure and separate log timing."""

import copy
from collections import Counter
from itertools import product
from random import Random

from source_pairs import operations

# isort: split
from plan import W, label
from replay_linear import Execution, alternatives
from routing import branch_code, require
from wide_vm import Invalid, P


def source(f, row):
    b, *rest = row
    flag = rest.pop() if f.flags else 0
    if f.product:
        a, c, d, e = rest
        x, y = a * c, d * e
    else:
        x, y = rest[:2] if len(rest) > 1 else (rest[0], rest[0])
    vals = [b, x, y]
    h = 1 << (f.w - 1)
    rc = []
    bits = []
    log = []

    def failure(message, where):
        return (
            (int.from_bytes(message.encode(), "big"), (), tuple(log), tuple(rc)),
            bits,
            where,
        )

    for i, (lhs, op, rhs) in enumerate(operations(f.kind, flag)):
        if i == 1 and flag and f.kind == "fence":
            return failure("blocked", "fence")
        if i == 1 and not flag and f.kind == "join":
            vals.append(y)
            continue
        left = rest[2] if f.kind == "different" and i == 1 else vals[lhs]
        right = vals[rhs]
        z = left + right if op == "+" else left - right
        valid = -h <= z < h
        if i < f.keep:
            bits.append(valid)
            if not valid:
                high = z >= h
                bits.append(high)
                rc.append(z - h if high else z + W + h)
                return failure(label(f.w, op, high), ("first", "second", "last")[i])
            rc.append(z + h)
            if f.w < 128:
                rc.append(z + W - h)
        else:
            require(valid, "claimed safe expression overflowed")
        vals.append(z)
        if i == 0 and f.kind == "logged":
            log.append(z % P)
    if f.kind == "deferred":
        log.append(vals[3] % P)
    return (
        (None, tuple(v % P for v in vals[3:]), tuple(log), tuple(rc)),
        bits,
        "returned",
    )


def inputs(f):
    h = 1 << (f.w - 1)
    n = 1 << (f.widths[1] - 1)
    flags = ((0,), (1,)) if f.flags else ((),)

    def grid(width):
        m = 1 << (width - 1)
        if f.product and m < h:
            return (-m, -1, 0, 1, m - 1)
        return (-m, 1 - m, -1, 0, 1, m - 2, m - 1)

    for tail in flags:
        yield (12, -4, 9, -2, 7)[: len(f.widths)] + tail
        for row in product(*(grid(w) for w in f.widths)):
            yield row + tail
        rng = Random(0x487669 + f.w)
        for _ in range(50):
            row = tuple(rng.randrange(-(1 << (w - 1)), 1 << (w - 1)) for w in f.widths)
            yield row + tail
            # Probe the threshold just below and just above the first
            # addition's upper limit even for large non-extremal offsets.
            dx = row[1] * row[2] if f.product else row[1]
            for b in (h - 1 - dx, h - dx, -h - dx, -h - 1 - dx):
                if -h <= b < h:
                    yield (b, *row[1:]) + tail
        if f.kind == "priceover":
            yield (0, -n, -n, -n, -n)


def mutate(f, row, expected, stats):
    # Change a single source in the recovered arithmetic. Keep a legal
    # instruction while introducing a wrong result on the ordinary input.
    pc = next(p for p, i in f.code.items() if i.flags == 8331)
    site = pc - 1
    require(f.code[site].flags in (18450, 18473, 18474, 18480), "unknown result")
    words = f.words.copy()
    # Replace the final result with the opening balance.
    b = -2 - len(f.widths) - f.flags
    words[site] = (18442 << 48) + ((32768 + b) << 32) + (32767 << 16) + 32768
    edited = copy.copy(f)
    edited.code = branch_code(words)
    require(Execution(edited, row).run()[:2] != expected[:2], "wrong delta survived")
    stats["result_edit"] += 1


def corrupt_guard(f, row, stop, stats):
    # Read the failed (nonzero) arithmetic result instead of its success
    # flag, entering the normal branch. The RC must reject that route.
    site = f.sites[0 if stop == "first" else 2]
    words = f.words.copy()
    require(f.code[site].dst == 0, "unexpected comparison")
    words[site] -= 1
    edited = copy.copy(f)
    edited.code = branch_code(words)
    try:
        Execution(edited, row).run()
    except Invalid as err:
        require(str(err) == "failed RC", "unrelated rejection")
        stats["guard_edit"] += 1
    else:
        raise ValueError("corrupted guard admitted failure")


def compare(a, b):
    counts = Counter(images=1, words_A=len(a.words), words_B=len(b.words))
    reached = set()
    checks = set()
    sample = None
    for row in inputs(a):
        rows = []
        for arm, f in zip("AB", (a, b), strict=True):
            expected, bits, stop = source(f, row)
            vm = Execution(f, row)
            observed = vm.run()
            require(
                observed == expected and vm.bits == bits,
                "wrong result, log, witness or RC",
            )
            if arm == "B":
                reached.update(vm.visited)
                if sample is None and b.changed:
                    mutate(b, row, expected, counts)
                if b.changed and stop in ("first", "second") and not counts[stop]:
                    corrupt_guard(b, row, stop, counts)
            mark = (arm, stop, tuple(bits), row[-1] if f.flags else None)
            if mark not in checks:
                checks.add(mark)
                require(
                    Execution(f, row, P - 1).run() == expected, "nonbinary mismatch"
                )
                counts["nonbinary"] += 1
                for forced in alternatives(bits):
                    try:
                        Execution(f, row, P - 1, forced).run()
                    except Invalid as err:
                        require(str(err) == "failed RC", "unrelated failure")
                        counts["bad_witness"] += 1
                    else:
                        raise ValueError("bad witness passed")
            rows.append((observed, vm, stop))
        (lhs, old, early), (rhs, new, late) = rows
        require(
            lhs[:3] == rhs[:3] and early == late, "different outcome or failure point"
        )
        counts["pairs"] += 1
        counts[early] += 1
        if lhs[2]:
            counts["logs"] += 1
            if early != "returned":
                counts["log_then_panic"] += 1
        if sample is None:
            require(early == "returned", "wrong sample")
            sample = (old.steps, new.steps, len(old.checks), len(new.checks))
        if old.steps < new.steps:
            counts["slower"] += 1
    counts.update(visited=len(reached), instructions=len(b.code))
    require(
        counts["first"] and counts["second"] and counts["returned"], "prefix coverage"
    )
    if b.changed:
        directions = {
            (arm, stop, bits[-1])
            for arm, stop, bits, _ in checks
            if stop in ("first", "second")
        }
        require(len(directions) == 8, "missing high or low failure")
    if a.kind == "fence":
        require(counts["fence"], "missing effect")
    if a.kind == "logged":
        require(counts["log_then_panic"], "missing observed write")
    if a.kind == "priceover":
        require(counts["last"], "missed one-endpoint overflow")
    return counts, sample
