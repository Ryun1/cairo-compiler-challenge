"""Execute full ABI frames using the same checked CASM subset as chunkcheck."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chunkcheck"))
from machine import Image, Invalid, Machine, P, Ptr, W, require

__all__ = ["MESSAGE", "A", "Debit", "Image", "Invalid", "P", "W", "model", "require"]

MESSAGE = int.from_bytes(b"u256_sub Overflow", "big")
A = (P - 1) // W


class Debit(Machine):
    def __init__(self, image, params, count, truth=1, fault=None):
        # The wrapper takes a range-check pointer and plain integers. There
        # is no gas argument, no span segment, and no dependent caller frame.
        super().__init__(image, (), 0, 0, truth=truth, fault=fault)
        cells = [Ptr("rc", self.rc), *params, Ptr("stack", 0), Ptr("halt", 0)]
        self.stack = {20 + i: x for i, x in enumerate(cells)}
        self.fp = self.ap = 20 + len(cells)
        self.limit = 100 + 40 * count
        # Supply a static instruction budget. Input reads stay disabled (n=0).
        self.terms = range(count)

    def step(self):
        require(self.steps < self.limit, "step bound")
        i = self.image.code[self.pc]
        if i.flags == 1031:
            self.steps += 1
            self.visited.add(self.pc)
            if self.pc in self.image.hints:
                self.hint(self.image.hints[self.pc])
            require(0 < i.imm < 32768, "unbounded stack allocation")
            self.ap += i.imm
            self.pc += i.length
            return True
        return super().step()

    def run(self):
        while self.step():
            pass
        rc, tag, x, y = (self.read(self.ap + i) for i in range(-4, 0))
        require(
            rc == Ptr("rc", self.rc + len(self.checks)) and self.fp == 0, "return frame"
        )
        require(
            not self.reads and not self.debits and tag in (0, 1),
            "unknown effect or tag",
        )
        if tag:
            require(
                (x, y) == (Ptr("panic", 0), Ptr("panic", 1)) and self.panic == MESSAGE,
                "panic payload",
            )
            value = None
        else:
            require(
                not self.allocated
                and self.panic is None
                and y == 0
                and type(x) is int
                and 0 <= x < W,
                "wrong u256 encoding",
            )
            value = x
        return value, tuple(self.checks)


def model(example, params, split):
    require(
        all(0 <= x < 1 << w for x, w in zip(params, example.widths, strict=True)),
        "outside typed source",
    )
    value = params[0]
    trace = []
    for i in example.charges:
        value -= params[i]
        trace.append(value % W)
        if value < 0:
            break
    result = value if value >= 0 else None
    if not split:
        return result, tuple(trace)
    # The new code checks the full difference once, even on an earlier
    # source underflow. Keep the prefix model as the expected return value.
    v = (params[0] - sum(params[i] for i in example.charges)) % P
    if v < W:
        require(result == v, "field alias")
        return result, (v,)
    q, r = divmod(v, W)
    require(result is None and 0 < q <= A and (q < A or r == 0), "bad negative residue")
    return None, (q, r, r + W - 1 if q == A else q + W - A)
