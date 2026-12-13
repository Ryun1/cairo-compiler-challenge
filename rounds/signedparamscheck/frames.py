"""Replay real typed entry frames and compare checked source arithmetic."""

from types import SimpleNamespace

from routing import require

# isort: split
# routing initializes the adjacent checked-machine libraries.
from kernels import Case
from machine import Machine, Ptr
from wide_vm import P, W, Wide, model

PRODUCT = SimpleNamespace(ex=Case("basic", ("i128", "i128")), mode="m")


class Frame(Wide):
    def __init__(self, image, role, values, truth=1, fault=None):
        block = image.blocks[role]
        for x, k in zip(values, block.widths, strict=True):
            require(-(1 << (k - 1)) <= x < 1 << (k - 1), "invalid typed input")
        super().__init__(
            SimpleNamespace(
                has_rc=block.rc, ex=image, code=image.code, hints=image.hints
            ),
            values,
            truth,
            fault,
        )
        self.pc = block.start
        self.calls = []
        # The base interpreter's fuel grows by 60 per input element. Keep
        # n=0 (no readable input segment) but allow 16 extra blocks of fuel.
        self.terms = range(16)
        require(self.n == 0, "input segment")

    def step(self):
        i = self.image.code[self.pc]
        if i.flags == 4356:
            self.calls.append(self.image.ex.entry[self.pc + i.imm])
        if i.flags != 1031:
            return Machine.step(self)
        require(self.steps < 1560 and 0 < i.imm <= 1024, "bad AP advance")
        self.visited.add(self.pc)
        self.steps += 1
        if self.pc in self.image.hints:
            self.hint(self.image.hints[self.pc])
        self.ap += i.imm
        self.pc += i.length
        return True

    def run(self):
        while self.step():
            pass
        require(
            self.fp == 0 and not self.debits and not self.reads, "unexpected effect"
        )
        if self.image.has_rc:
            require(
                self.read(self.ap - 8) == Ptr("rc", self.rc + len(self.checks)),
                "wrong RC return",
            )
        else:
            require(not self.checks, "unexpected RC")
        tag, *data = [self.read(self.ap + i) for i in range(-7, 0)]
        if tag == 1:
            require(
                data == [0] * 4 + [Ptr("panic", 0), Ptr("panic", 1)]
                and type(self.panic) is int,
                "wrong panic frame",
            )
            return self.panic, (), tuple(self.checks)
        require(
            tag == 0 and not self.allocated and self.panic is None,
            "wrong success frame",
        )
        return None, tuple(data), tuple(self.checks)


class Panic(Exception):
    pass


def oracle(image, role, values):
    a, b, c, d = values
    if role in ("apply", "original"):
        role = image.blocks[role].targets[0]
    k = image.width
    h = 1 << (k - 1)
    plan = image.mask[role]
    cells = []
    tests = []
    path = []

    def op(x, kind, y):
        step = plan[len(path)]
        require(kind == step.lower(), "wrong source operation")
        path.append(step)
        z = {"m": x * y, "a": x + y, "s": x - y}[kind]
        ok = -h <= z < h
        if step.islower():
            require(ok, "wrong check elimination")
            return z
        if k == 128 and kind == "m":
            (error, _, rc), bits = model(PRODUCT, (x, y), ())
            cells.extend(rc)
            tests.extend(bits)
            if error is not None:
                raise Panic(error)
            return z
        tests.append(ok)
        if ok:
            cells.append(z + h)
            if k != 128:
                cells.append(z + W - h)
            return z
        high = h <= z
        tests.append(high)
        cells.append(z - h if high else z + W + h)
        op_name = {"a": "add", "s": "sub", "m": "mul"}[kind]
        suffix = "Overflow" if high or kind == "m" else "Underflow"
        raise Panic(int.from_bytes(f"i{k}_{op_name} {suffix}".encode(), "big"))

    def mul(x, y):
        return op(x, "m", y)

    def sub(x, y):
        return op(x, "s", y)

    def add(x, y):
        return op(x, "a", y)

    try:
        # The i32 and i64 bodies share identical products. The checked
        # i128 source uses separate calls, including the commuted pair.
        ab, cd = mul(a, b), mul(c, d)
        first = sub(ab, cd)
        second = add(add(add(a, b), c), d)
        third = sub(mul(b, c), mul(a, d))
        bd, ca = mul(b, d), mul(c, a)
        fourth = sub(bd, ca)
        if k == 128:
            fifth = add(sub(mul(a, b), mul(c, d)), mul(c, d))
            last = add(mul(a, c), mul(b, d))
        else:
            fifth = add(sub(ab, cd), cd)
            last = add(ca, bd)
        require("".join(path) == plan, "missing operation")
        result = (first, second, third, fourth, fifth, last)
        require(
            result
            == (
                a * b - c * d,
                a + b + c + d,
                b * c - a * d,
                b * d - c * a,
                a * b - c * d + c * d,
                a * c + b * d,
            ),
            "source drift",
        )
        return (None, tuple(v % P for v in result), tuple(cells)), tests, len(path)
    except Panic as err:
        return (err.args[0], (), tuple(cells)), tests, len(path)
