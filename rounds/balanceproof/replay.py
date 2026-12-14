"""Independent instruction replay, including unchanged and non-fused controls."""

import itertools
import random
from collections import Counter

from bind_image import Image, abi
from images import load
from inputs import cases
from machine import Invalid, Machine, P, Ptr, W, require

H = (P - 1) // W
DEBIT = "u128_sub Overflow"
CREDIT = "u128_add Overflow"


class Function(Image):
    def __init__(self, row):
        # The chunk machine accepts jnz against AP only. Keep the single
        # FP variant distinct during execution and check its target too.
        ws = row["words"].copy()
        pc = 0
        self.fp_jump = set()
        while pc < len(ws):
            f = ws[pc] >> 48
            if f == 519:
                self.fp_jump.add(pc)
                ws[pc] -= 1 << 48
            pc += 1 + bool(f & 4)
        super().__init__({**row, "words": ws})


class Standalone(Machine):
    def __init__(self, image, values, *, fault=None, truth=1, alias=False):
        super().__init__(image, (), 0, 0, fault=fault, truth=truth)
        self.alias = alias
        cells = [Ptr("rc", self.rc), *values, Ptr("stack", 0), Ptr("halt", 0)]
        self.stack = dict(enumerate(cells, 23))
        self.ap = self.fp = self.base = 23 + len(cells)
        self.terms = range(32)

    def hint(self, spec):
        if self.alias and spec[0] == "DivMod":
            v, base, q, r = (self.expression(k) for k in spec[1:])
            require(base == W, "unexpected divisor")
            hi, lo = divmod(v + P, W)
            self.witnesses.append((self.pc, spec[0]))
            self.put(q, hi)
            self.put(r, lo)
        else:
            super().hint(spec)

    def step(self):
        require(self.steps < 1200, "step bound")
        i = self.image.code[self.pc]
        if self.pc in self.image.fp_jump:
            require(
                i.flags == 518 and self.pc not in self.image.hints,
                "conditional control",
            )
            self.steps += 1
            self.visited.add(self.pc)
            self.pc += i.imm if self.read(self.fp + i.dst) != 0 else i.length
            return True
        if i.flags == 1031:
            self.steps += 1
            self.visited.add(self.pc)
            if self.pc in self.image.hints:
                self.hint(self.image.hints[self.pc])
            require(0 < i.imm < 32768, "unexpected AP change")
            self.ap += i.imm
            self.pc += i.length
            return True
        return super().step()

    def result(self):
        while self.step():
            pass
        rc, tag, x, y = (self.read(self.ap + i) for i in range(-4, 0))
        require(
            self.fp == 0 and rc == Ptr("rc", self.rc + len(self.checks)),
            "pointer return",
        )
        require(not self.reads and not self.debits, "unexpected effects")
        if tag == 0:
            require(
                x == 0 and type(y) is int and 0 <= y < W and not self.allocated,
                "bad return",
            )
            return y
        require(tag == 1 and self.allocated and self.panic is not None, "missing panic")
        require(x == Ptr("panic", 0) and y == Ptr("panic", 1), "panic span")
        return self.panic.to_bytes((self.panic.bit_length() + 7) // 8, "big").decode()


def split(v):
    x = v % P
    if x < W:
        return [x]
    a, b = divmod(x, W)
    return [a, b, (b + W - 1) if a == H else (a + W - H)]


def expected(name, case, values):
    if case is None:
        b, x, y = values
        if name == "right":
            return DEBIT if x < y or b < x - y else b - (x - y), None
        v = b - 5 * x
        rc = split(v)
        if v < 0:
            return DEBIT, rc
        if name == "middle" and y == 0:
            return "checkpoint", rc
        if name == "restore":
            v += y
            rc.append(v % W)
            if v >= W:
                return CREDIT, rc
            y = x
        else:
            require(name in ("middle", "observe"), "unknown case")
        last = v - 5 * y
        rc.extend(split(last))
        return DEBIT if last < 0 else (v if name == "observe" else last), rc
    amount = sum(k * x for k, x in zip(case.weights, values, strict=True))
    if case.debit:
        amount = values[0] - amount
    if name == "fork":
        p = values[0] + values[1]
        if p >= W:
            return CREDIT, [p - W]
        checks = [p, *split(amount)]
    elif case.post:
        half = amount // 2
        checks = split(half)
        if half < W:
            checks.append(amount % W)
    else:
        checks = split(amount)
    return DEBIT if amount < 0 else (CREDIT if amount >= W else amount), checks


def vectors(case):
    n = len(case.weights) if case else 3
    edges = (0, 1, 2, 5, W // 2, W - 1)
    if not case:
        # -1 is the only canonical field residue with high limb H.
        # Exercise its singleton ceiling case at either split.
        yield from ((4, 1, 0), (9, 1, 1), (9, 1, 0))
        yield from itertools.product(edges, repeat=3)
        return
    for x in edges:
        yield (x,) * n
    # Move one input across all its fitted and overflowing boundaries.
    for i, w in enumerate(case.weights):
        hits = {0, 1, W - 1}
        if w:
            hits.update(((W - 1) // w, W // w, ((W - 1) // w) + 1))
        for v in sorted(hits):
            if v < W:
                yield tuple(v if i == j else 0 for j in range(n))
    if case.debit:
        charges = list(range(n))
        if case.weights[0] == 0:
            total = sum(k * x for k, x in zip(case.weights, charges, strict=True))
            for x in (total - 1, total, total + 1, W - 1):
                yield (x, *charges[1:])
        yield (0, *(W - 1 for _ in range(n - 1)))
    rng = random.Random(case.name)
    for _ in range(24):
        yield tuple(rng.randrange(W) for _ in range(n))
        yield tuple(rng.randrange(65) for _ in range(n))


def reject(vm):
    try:
        vm.result()
    except Invalid:
        return
    raise ValueError(("forged witness accepted", vm.fault, vm.witnesses))


def main():
    d = load()
    by_name = {c.name: c for c in cases()}
    for tree, rows in d["runs"].items():
        totals = Counter()
        misses = Counter()
        for name, row in rows.items():
            image = Function(row)
            case = by_name.get(name)
            abi(row["sierra"], len(case.weights) if case else 3)
            fused = "DivMod" in row["hints"]
            visited = set()
            paths = set()
            stack = set()
            for values in sorted(set(vectors(case))):
                want, cells = expected(name, case, values)
                vm = Standalone(image, values)
                try:
                    answer = vm.result()
                    require(answer == want, f"return mismatch {answer} != {want}")
                    if fused:
                        require(cells == vm.checks, "mismatched RC trace")
                except Exception as err:
                    raise ValueError((tree, name, values)) from err
                totals["panics" if isinstance(want, str) else "success"] += 1
                stack.add(vm.ap - vm.base)
                visited.update(vm.visited)
                if not fused:
                    continue
                totals["verified_RC"] += 1
                key = (
                    tuple(vm.witnesses),
                    len(cells),
                    want if isinstance(want, str) else None,
                    H in cells,
                )
                if key in paths:
                    continue
                paths.add(key)
                forged = Standalone(image, values, truth=P - 1)
                require(
                    forged.result() == want and forged.checks == cells,
                    "nonzero comparison flag",
                )
                totals["noncanonical_true"] += 1
                for j, (pc, tag) in enumerate(vm.witnesses):
                    if tag == "TestLessThan":
                        reject(Standalone(image, values, fault=(j, "flip")))
                        totals["flag_reject"] += 1
                        if (
                            pc + 2 in image.hints
                            and image.hints[pc + 2][0] == "DivMod"
                            and pc + 2 not in vm.visited
                        ):
                            # Force the wide branch for a small value, then
                            # provide the limbs of v+P instead of v.
                            reject(
                                Standalone(image, values, fault=(j, "flip"), alias=True)
                            )
                            totals["alias_reject"] += 1
                    elif tag == "DivMod":
                        for tweak in ("x", "y", "compensate"):
                            reject(Standalone(image, values, fault=(j, tweak)))
                            totals["limb_reject"] += 1
                        reject(Standalone(image, values, alias=True))
                        totals["alias_reject"] += 1
            require(len(stack) == 1, f"path-dependent AP {tree}/{name} {stack}")
            if fused:
                totals["fused"] += 1
                missed = set(image.code) - visited
                expected_unvisited = set()
                for pc, hint in image.hints.items():
                    if hint[0] != "DivMod":
                        continue
                    base = pc - 2
                    expected_unvisited.add(base + 20)
                    if case and (
                        not case.debit
                        or (
                            case.weights[0]
                            and 1 not in (case.weights[0] - 1, *case.weights[1:])
                        )
                    ):
                        expected_unvisited.update((base + 11, base + 13))
                require(
                    missed == expected_unvisited,
                    f"coverage {name} {missed} {expected_unvisited}",
                )
                misses[name] = len(missed)
                totals["unvisited"] += len(missed)
                totals["visited"] += len(visited)
        print(tree, dict(sorted(totals.items())), flush=True)
        print("highest unvisited counts", misses.most_common(4))


if __name__ == "__main__":
    main()
