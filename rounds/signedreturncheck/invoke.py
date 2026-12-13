"""Signed call frames with an explicit segment for the mutable one-cell log."""

from graphs import BOOL, require

# isort: split
from frames import PRODUCT
from machine import Machine, Ptr
from wide_vm import P, W, Wide, model


class Frame(Wide):
    def __init__(self, image, params, truth=1, fault=None):
        for x, kind in zip(params, image.inputs, strict=True):
            if kind == BOOL:
                lo, hi = 0, 2
            elif kind == "u8":
                lo, hi = 0, 256
            else:
                hi = 1 << (int(kind[1:]) - 1)
                lo = -hi
            require(lo <= x < hi, "argument range")
        super().__init__(image, params, truth, fault)
        self.log = None
        self.accesses = []
        self.calls = []

    def step(self):
        op = self.image.code[self.pc]
        if op.flags == 4356:
            self.calls.append(self.image.role[self.pc + op.imm])
        if op.flags == 519:
            require(
                self.pc not in self.image.hints and self.steps < 300,
                "unexpected branch",
            )
            cond = self.read(self.fp + op.dst)
            require(type(cond) is int and 0 <= cond < P, "invalid selector")
            self.steps += 1
            self.visited.add(self.pc)
            self.pc += op.imm if cond else op.length
            return True
        return super().step()

    def hint(self, spec):
        if self.image.kind == "read" and self.pc == 0:
            require(
                spec == ("AllocSegment", ("cell", "AP", 0)) and self.log is None,
                "array allocation",
            )
            self.log = {}
            self.witnesses.append((self.pc, spec[0]))
            self.put(self.ap, Ptr("log", 0))
        else:
            super().hint(spec)

    def indirect(self, base, off, dest):
        ptr = self.read(base)
        if not isinstance(ptr, Ptr) or ptr.seg != "log":
            return Machine.indirect(self, base, off, dest)
        require(self.log is not None and ptr.shift(off) == Ptr("log", 0), "log address")
        if dest in self.stack:
            val = self.read(dest)
            require(
                type(val) is int and self.log.setdefault(0, val) == val, "immutable log"
            )
            self.accesses.append("write")
        else:
            require(0 in self.log, "uninitialized log")
            self.put(dest, self.log[0])
            self.accesses.append("read")

    def run(self):
        while self.step():
            pass
        require(
            self.fp == 0 and not self.debits and not self.reads, "unexpected effect"
        )
        width = {"read": 4, "calc": 3, "maybe": 2, "quote": 2}[self.image.kind]
        if self.image.has_rc:
            require(
                self.read(self.ap - width - 2) == Ptr("rc", self.rc + len(self.checks)),
                "RC return",
            )
        else:
            require(not self.checks, "implicit RC")
        tag, *values = [self.read(self.ap + i) for i in range(-width - 1, 0)]
        if tag == 1:
            require(
                values == [0] * (width - 2) + [Ptr("panic", 0), Ptr("panic", 1)]
                and type(self.panic) is int,
                "panic return frame",
            )
            return self.panic, (), tuple(self.checks)
        require(tag == 0 and not self.allocated and self.panic is None, "success frame")
        if self.image.kind == "maybe":
            require(values[0] == 0, "scalar padding")
            values = values[1:]
        return None, tuple(values), tuple(self.checks)


def expected(image, params):
    h = 1 << (image.k - 1)
    cells = ()
    bits = []
    if image.kind == "maybe":
        x, y, p = params
        z = (x if p else y) + x
        if not -h <= z < h:
            high = z >= h
            label = "Overflow" if high else "Underflow"
            error = int.from_bytes(f"i{image.k}_add {label}".encode(), "big")
            return (error, (), (z - h if high else z + W + h,)), [False, high]
        return (None, (z % P,), (z + h,) if image.k == 128 else (z + h, z + W - h)), [
            True
        ]
    if image.kind == "calc":
        x, y, p, q = params
        a = x if p else -7
        b = (x if p else y) if q else 12
        out = (a, b, a * b)
    elif image.kind == "read":
        x, p, b = params
        a = x if p else -10
        out = (a, a * b, x, 1)
    else:
        x, y, band, b = params
        a = (x, y, -1000, 1000)[min(band, 3)]
        out = (a, a * b)
    n = 1 << (image.w - 1)
    require(-n <= a < n and -n <= b < n and -h <= a * b < h, "expected returned bound")
    if image.has_rc:
        if image.k == 128:
            (error, _, cells), bits = model(PRODUCT, (a, b), ())
            require(error is None, "unexpected multiplication failure")
        else:
            cells = (a * b + h, a * b + W - h)
            bits = [True]
    return (None, tuple(i % P for i in out), cells), bits


def execute(image, params, truth=1):
    want, bits = expected(image, params)
    frame = Frame(image, params, truth)
    result = frame.run()
    require(result == want and frame.bits == bits, "return, hint or checks")
    if image.kind == "read":
        require(
            frame.log == {0: params[0] % P} and frame.accesses == ["write", "read"],
            "log contents",
        )
    else:
        require(frame.log is None and not frame.accesses, "unexpected log")
    return frame, result
