"""Independent full instruction replay for both old and new control-flow graphs."""

import itertools
import random
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from paths import expected

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "signedcheck"))
from evaluate import (
    Invalid,
    P,
    Program,
    Signed,
    W,
    alternatives,
    decode,
    hints,
    require,
)
from examples import bounds, operate

sys.path.remove(str(HERE.parent / "signedcheck"))


def branch_code(words):
    # The base subset has AP-relative jnz. Decode its FP-relative
    # counterpart with identical operand layout and branch validation.
    normalized = words.copy()
    flags = []
    pc = 0
    while pc < len(words):
        opcode = words[pc] >> 48
        if opcode == 519:
            normalized[pc] -= 1 << 48
            flags.append(pc)
        pc += 1 + bool(opcode & 4)
    code = decode(normalized)
    for pc in flags:
        i = code[pc]
        require(i.lhs == -1 and i.rhs == 1 and i.imm >= 2, "unsupported conditional")
        code[pc] = replace(i, flags=519)
    return code


class Graph(Program):
    def __init__(self, raw, ex, candidate):
        self.ex = ex
        self.raw = raw
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = {} if raw["hints"] == "[]" else hints(raw["hints"])
        self.candidate = candidate
        count = ex.shape.after if candidate else ex.shape.before
        self.elided = (False,) * count
        self.has_rc = bool(count)
        self.check_hints()
        self.branches = [pc for pc, i in self.code.items() if i.flags == 519]
        require(len(self.branches) == ex.flags, "selector count")


class VM(Signed):
    def __init__(self, image, params, truth=1, force=()):
        super().__init__(image, params, truth, force)
        self.flags = {self.fp - 3 - j for j in range(image.ex.flags)}
        self.decisions = []

    def step(self):
        i = self.image.code[self.pc]
        if i.flags != 519:
            return super().step()
        require(self.pc not in self.image.hints and self.steps < 300, "bad conditional")
        selector = self.fp + i.dst
        require(selector in self.flags, "condition outside selector frame")
        flag = self.read(selector)
        require(flag in (0, 1), "nonboolean selector")
        self.steps += 1
        self.visited.add(self.pc)
        self.decisions.append(flag)
        self.pc += i.imm if flag else i.length
        return True


class Panic(Exception):
    pass


def oracle(g, params, flags):
    h = 1 << (g.ex.width - 1)
    rc = []
    bits = []

    def checked(x, op, y):
        n = operate(x, op, y)
        ok = -h <= n < h
        bits.append(ok)
        if ok:
            rc.append(n + h)
            if 2 * h < W:
                rc.append(n + W - h)
            return n
        high = n >= h
        bits.append(high)
        rc.append(n - h if high else n + W + h)
        label = "add" if op == "+" else "sub"
        kind = "Overflow" if high else "Underflow"
        raise Panic(int.from_bytes(f"{g.ex.out}_{label} {kind}".encode(), "big"))

    def safe(x, op, y):
        n = operate(x, op, y)
        require(-h <= n < h, "incorrectly removed failure")
        return n

    try:
        output = expected(
            g.ex, params, flags, safe if g.candidate else checked, checked
        )
        require(all(-h <= v < h for v in output), "bad return width")
        return (None, tuple(v % P for v in output), tuple(rc)), bits
    except Panic as panic:
        return (panic.args[0], (), tuple(rc)), bits


def values(ex):
    intervals = [bounds(t) for t in ex.inputs]
    full = (
        ex.inputs == ("i8", "i8") and ex.width == 16 and ex.kind in ("simple", "nested")
    )
    if full:
        yield from ((x, True) for x in itertools.product(range(-128, 128), repeat=2))
        return
    grids = [
        sorted({lo, hi, lo + 1, hi - 1, 0, max(lo, -1), 1}) for lo, hi in intervals
    ]
    rng = random.Random(0xC017)
    for x in itertools.product(*grids):
        yield x, False
    for _ in range(32):
        yield tuple(rng.randint(a, b) for a, b in intervals), False


def replay(g, params, flags, sample, stats):
    result, bits = oracle(g, params, flags)
    inputs = params + flags
    vm = VM(g, inputs)
    require(vm.run() == result and vm.bits == bits, "wrong result, panic, RC or hint")
    require(tuple(vm.decisions) == flags, "wrong selector order")
    if sample and bits:
        require(VM(g, inputs, P - 1).run() == result, "nonbinary truth")
        stats["nonbinary"] += 1
        for forced in alternatives(bits):
            try:
                VM(g, inputs, P - 1, forced).run()
            except Invalid as error:
                require(str(error) == "failed RC", "unrelated rejection")
                stats["bad_hints"] += 1
            else:
                raise ValueError("unjustified exit")
    return result, vm


def differential(a, b):
    stats = Counter()
    visited = set()
    ex = a.ex
    for flags in ex.paths():
        stats["paths"] += 1
        panics = set()
        for i, (params, full) in enumerate(values(ex)):
            sample = not full or i % 503 == 0
            before, vm_a = replay(a, params, flags, sample, stats)
            after, vm_b = replay(b, params, flags, sample, stats)
            require(before[:2] == after[:2], "observable changed")
            stats["pairs"] += 1
            stats["exhaustive"] += full
            stats["negative_cells"] += sum(v > P // 2 for v in after[1])
            stats["panic" if after[0] else "ok"] += 1
            if after[0] is not None:
                panics.add(after[0])
            visited.update(vm_b.visited)
            stats["rc_before"] += len(before[2])
            stats["rc_after"] += len(after[2])
            stats["steps_before"] += vm_a.steps
            stats["steps_after"] += vm_b.steps
        if ex.kind in ("left", "right"):
            require(len(panics) == 2, "missing checked suffix exit")
    if ex.shape.before != ex.shape.after:
        require(set(b.code) == visited, "unreached instruction")
        stats["visited"] += len(visited)
    return stats
