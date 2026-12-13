"""Concrete comparison with arbitrary truth values, limb faults and exact panics."""

from collections import Counter
from itertools import product
from random import Random

from series import formulas, require

# isort: split
from frames import PRODUCT
from plan import label
from replay_linear import Execution
from wide_vm import Invalid, P, W, Wide, model


class Frame(Execution):
    def run(self):
        if self.image.has_rc:
            return super().run()
        err, result, checks = Wide.run(self)
        return err, result, tuple(self.writes), checks


class Panic(Exception):
    pass


def oracle(f, args):
    x, y, u, v = args[:4]
    s, h = 1 << (f.s - 1), 1 << (f.w - 1)
    require(all(-s <= n < s for n in (x, y, u, v)), "typed factor")
    cells = []
    bits = []
    log = []
    step = 0

    def check(z, op):
        nonlocal step
        step += 1
        ok = -h <= z < h
        bits.append(ok)
        if ok:
            cells.append(z + h)
            if f.w < 128:
                cells.append(z + W - h)
            return z
        high = z >= h
        bits.append(high)
        cells.append(z - h if high else z + W + h)
        message = f"i{f.w}_mul Overflow" if op == "m" else label(f.w, op, high)
        raise Panic(int.from_bytes(message.encode(), "big"))

    def wide(a, b):
        nonlocal step
        if f.w != 128:
            return check(a * b, "m")
        step += 1
        (error, _, rc), flags = model(PRODUCT, (a, b), ())
        bits.extend(flags)
        cells.extend(rc)
        if error is not None:
            raise Panic(error)
        return a * b

    try:
        if f.kind == "wide":
            a, b = wide(x, y), wide(u, v)
            net = check(a - b, "-")
            if f.w == 128:
                answer = check(net + wide(v, u), "+")
            else:
                answer = net + b
            require(answer == a, "wide restoration")
            out = (answer, net)
        else:
            flag = args[-1] if f.flags else 0
            _, _, answer, final = formulas(f.kind, flag)
            for op, term in f.checks(flag):
                check(term.evaluate(args), op)
            out = (answer.evaluate(args), final.evaluate(args))
            require(all(-h <= v < h for v in out), "removed panic was reachable")
            if f.changed:
                require(out[0] == x * y, "wrong restored product")
            if f.kind == "logged":
                log.append((x * y - u * v) % P)
        return (None, tuple(v % P for v in out), tuple(log), tuple(cells)), bits, step
    except Panic as err:
        return (err.args[0], (), tuple(log), tuple(cells)), bits, step


def inputs(f):
    n = 1 << (f.s - 1)
    for flags in ((0,), (1,)) if f.flags else ((),):
        yield (7, 5, -13, 17) + flags
        yield (-n, -n, -n, -n) + flags
        yield (-n, -1, 1, 1) + flags
        yield (-n, 1, 1, 1) + flags
        yield (n - 1, 1, -1, 1) + flags
        yield (0, 1, -n, -1) + flags
        grid = (-n, 1 - n, -1, 0, 1, n - 1)
        for row in product(grid, repeat=4):
            yield row + flags
        rng = Random(0xA46)
        for _ in range(32):
            yield tuple(rng.randint(-n, n - 1) for _ in range(4)) + flags


def invalid(f, row, vm, expect, stats):
    require(Frame(f, row, P - 1).run() == expect, "nonbinary failure")
    stats["nonbinary"] += 1
    for j, (_, kind) in enumerate(vm.witnesses):
        if kind == "AllocSegment":
            continue
        edits = {
            "DivMod": ("x", "y", "compensate"),
            "WideMul128": ("upper", "lower", "compensate"),
        }.get(kind, ("flip",))
        for edit in edits:
            bad = Frame(f, row, P - 1)
            bad.fault = (j, edit)
            try:
                bad.run()
            except Invalid as err:
                require(
                    str(err) in ("failed RC", "inconsistent memory"),
                    "unrelated rejection",
                )
                stats["bad_" + kind] += 1
            else:
                raise ValueError("invalid hint admitted")


def verify(a, b):
    stats = Counter()
    edges = set()
    seen = set()
    sample = None
    for i, row in enumerate(inputs(a)):
        pair = []
        for arm, f in zip("AB", (a, b), strict=True):
            want, flags, step = oracle(f, row)
            vm = Frame(f, row)
            got = vm.run()
            require(
                got == want and vm.bits == flags, "return value, RC, log or witness"
            )
            if i < 6 or i % 401 == 0:
                invalid(f, row, vm, got, stats)
            pair.append((vm, got, step))
            stats["steps_" + arm] += vm.steps
            stats["rc_" + arm] += len(vm.checks)
        (left, old, _), (right, new, j) = pair
        require(old[:3] == new[:3], "visible drift")
        if not i:
            sample = (left.steps, right.steps, len(left.checks), len(right.checks))
        seen.update(right.visited)
        stats["pairs"] += 1
        stats["negative_cells"] += sum(v > P // 2 for v in new[1])
        stats["logged"] += len(new[2])
        if new[0] is not None:
            stats["panic"] += 1
            edges.add(j)
        if i == 1:
            if b.kind == "prefix":
                require(j == 1 and new[0] is not None, "prefix lost")
            elif b.changed and b.kind != "logged":
                require(j == b.keep and new[0] is not None, "final panic lost")
    if b.kind == "wide":
        require({1, 2, 3} <= edges, "wide failure order")
    if b.kind == "logged":
        require(not edges, "restored log can fail")
    if b.kind == "prefix":
        require(edges == {1}, "first sum must dominate")
    stats["visited"] += len(seen)
    stats["instructions"] += len(b.code)
    return stats, sample
