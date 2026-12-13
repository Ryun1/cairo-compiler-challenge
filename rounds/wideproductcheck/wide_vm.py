"""Replay both the original magnitude helper and its scalar replacement."""

import re
import sys
from pathlib import Path

from kernels import K, expected

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "signedjoincheck"))
sys.path.insert(1, str(HERE.parent / "chunkcheck"))
from machine import Machine
from replay import VM, Invalid, P, W, bounds, branch_code, hints, require

__all__ = [
    "MUL",
    "H",
    "Invalid",
    "K",
    "P",
    "Program",
    "W",
    "Wide",
    "bounds",
    "model",
    "require",
    "validate",
]
H = W // 2
MUL = int.from_bytes(b"i128_mul Overflow", "big")


def wide_hints(text):
    if text == "[]":
        return {}
    # Reuse the four-operand parser, then restore the distinct operation.
    labels = {
        int(pc): kind for pc, kind in re.findall(r"\((\d+), \[Core\(Core\((\w+) ", text)
    }
    normalized = (
        text.replace("WideMul128 {", "DivMod {")
        .replace(", high: ", ", quotient: ")
        .replace(", low: ", ", remainder: ")
    )
    parsed = hints(normalized)
    require(labels.keys() == parsed.keys(), "hint PC")
    for pc, name in labels.items():
        require(
            name == parsed[pc][0] or name == "WideMul128" and parsed[pc][0] == "DivMod",
            "hint name",
        )
        parsed[pc] = (name, *parsed[pc][1:])
    return parsed


class Program:
    def __init__(self, raw, ex, candidate):
        self.raw = raw
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.ex = ex
        self.candidate = candidate
        self.mode = ex.modes[int(candidate)]
        self.has_rc = bool(self.mode)
        require(self.hints.keys() <= self.code.keys(), "hint off instruction")


class Wide(VM):
    def __init__(self, image, params, truth=1, fault=None):
        super().__init__(image, params, truth)
        self.fault = fault

    def hint(self, spec):
        name, *args = spec
        if name == "DivMod":
            return Machine.hint(self, spec)
        if name not in ("TestLessThanOrEqual", "WideMul128"):
            return super().hint(spec)
        values = [self.expression(v) for v in args]
        i = len(self.witnesses)
        self.witnesses.append((self.pc, name))
        edit = self.fault[1] if self.fault and self.fault[0] == i else None
        if name == "TestLessThanOrEqual":
            a, b, dst = values
            require(a == W and 0 <= b < P, "wrong magnitude predicate")
            flag = a <= b
            self.bits.append(flag)
            if edit == "flip":
                flag = not flag
            self.put(dst, self.truth if flag else 0)
        else:
            a, b, hi, lo = values
            upper, lower = divmod(a * b, W)
            if edit == "upper":
                upper += 1
            if edit == "lower":
                lower += 1
            if edit == "compensate":
                upper -= 1
                lower += W
            self.put(hi, upper % P)
            self.put(lo, lower % P)


class Panic(Exception):
    pass


def model(p, params, flags):
    cells = []
    tests = []
    ops = []

    def product(x, y):
        # Unsigned multiplication of the two absolute magnitudes.
        a, b = abs(x), abs(y)
        high, low = divmod(a * b, W)
        a1, a0 = divmod(a, K)
        q, r = divmod(a1 * b, K)
        carry, limb = divmod(a0 * b + r * K, W)
        require(q + carry == high and limb == low, "limb reconstruction")
        cells.extend(
            (
                x % W,
                y % W,
                a0 + W - K,
                a0,
                a1,
                r + W - K,
                r,
                q,
                carry + W - 2 * K,
                carry,
                low,
            )
        )
        tests.extend((x < 0, y < 0))
        if high:
            raise Panic(MUL)
        neg = (x < 0) != (y < 0)
        threshold = H + int(neg)
        ok = low < threshold
        tests.append(ok)
        cells.append((low - threshold) % W)
        if not ok:
            raise Panic(MUL)
        result = -low if neg else low
        require(result == x * y and -H <= result < H, "incorrect magnitude")
        return result

    def action(x, op, y):
        value = {"m": x * y, "a": x + y, "s": x - y}[op]
        i = len(ops)
        ops.append(op)
        removed = len(p.ex.modes[0]) - len(p.mode)
        if i < removed:
            require(-H <= value < H, "unsound omission")
            return value
        require(p.mode[i - removed] == op, "wrong retained operation")
        if op == "m":
            return product(x, y)
        ok = -H <= value < H
        tests.append(ok)
        cells.append((value + H) % W)
        if not ok:
            tests.append(value >= H)
            name = "add" if op == "a" else "sub"
            suffix = "Overflow" if value >= H else "Underflow"
            raise Panic(int.from_bytes(f"i128_{name} {suffix}".encode(), "big"))
        return value

    try:
        result = expected(p.ex, params, flags, action)
        require("".join(ops) == p.ex.modes[0], "source operation order")
        return (None, tuple(v % P for v in result), tuple(cells)), tests
    except Panic as panic:
        return (panic.args[0], (), tuple(cells)), tests


def validate(p, helpers):
    def ap(n):
        return ("cell", "AP", n)

    def read(n):
        return ("read", ap(n))

    def imm(v):
        return ("imm", v % P)

    def sign(cell, bias):
        return (
            "TestLessThanOrEqual",
            imm(W),
            ("sum", ("read", cell), imm(bias)),
            ap(0),
        )

    want = {}
    start = len(p.words)
    if "m" in p.mode:
        [start] = [pc - 46 for pc, spec in p.hints.items() if spec[0] == "WideMul128"]
        kind = "add" if "a" in p.mode else ("sub" if "s" in p.mode else "")
        require(
            helpers.setdefault(kind, p.words[start:]) == p.words[start:],
            "helper variation",
        )
        calls = [
            pc for pc, i in p.code.items() if i.flags == 4356 and pc + i.imm == start
        ]
        require(len(calls) == p.mode.count("m"), "multiplication helper count")
        want.update(
            {
                start: sign(("cell", "FP", -4), 0),
                start + 23: sign(("cell", "FP", -3), 0),
                start + 46: ("WideMul128", read(-8), read(-2), ap(0), ap(1)),
                start + 48: ("DivMod", read(-10), imm(K), ap(1), ap(0)),
                start + 58: ("DivMod", read(-1), imm(K), ap(0), ap(1)),
                start + 69: ("DivMod", read(2), imm(W), ap(-1), ap(-13)),
                start + 82: sign(ap(-16), -H),
                start + 106: sign(ap(-16), -H - 1),
            }
        )
    if "a" in p.mode or "s" in p.mode:
        [i, j] = [pc for pc, ins in p.code.items() if pc < start and ins.flags == 2566]
        require(j == i + 2, "checked branch layout")
        want[i] = ("TestLessThan", ("sum", read(-1), imm(H)), imm(W), ap(0))
        want[j] = ("TestLessThan", read(-2), imm(W), ap(0))
    if p.mode:
        want[len(p.words) - 7] = ("AllocSegment", ap(0))
    require(want == p.hints, "hint operand or location")
    return start
