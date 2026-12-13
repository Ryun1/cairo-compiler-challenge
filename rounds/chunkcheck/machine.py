"""A closed interpreter for the instruction and hint forms in the recorded functions.

The code segment uses signed immediates before reduction. User data, stack,
range checks, panic payload and saved return PCs are distinct segments.
"""

import re
from dataclasses import dataclass

P = 2**251 + 17 * 2**192 + 1
W = 2**128
U = 2**64


class Invalid(Exception):
    """The constraints or an ABI, address or control invariant were violated."""


def require(ok, reason):
    if not ok:
        raise Invalid(reason)


@dataclass(frozen=True, slots=True)
class Ptr:
    seg: str
    off: int

    def shift(self, n):
        value = (self.off + n) % P
        require(value < U, "unrepresentable address")
        return Ptr(self.seg, value)


def add(x, y):
    if isinstance(y, Ptr):
        x, y = y, x
    require(type(y) is int, "two pointers added")
    return x.shift(y) if isinstance(x, Ptr) else (x + y) % P


def sub(x, y):
    if isinstance(y, Ptr):
        require(isinstance(x, Ptr) and x.seg == y.seg, "different segments")
        return (x.off - y.off) % P
    return add(x, -y)


REF = r"CellRef \{ register: (AP|FP), offset: (-?\d+) \}"
IMM = r"Immediate\(BigIntAsHex \{ value: (-?\d+) \}\)"
FIELDS = {
    "TestLessThan": "lhs rhs dst",
    "TestLessThanOrEqual": "lhs rhs dst",
    "TestLessThanOrEqualAddress": "lhs rhs dst",
    "LinearSplit": "value scalar max_x x y",
    "DivMod": "lhs rhs quotient remainder",
    "AllocSegment": "dst",
}


def argument(text):
    if m := re.fullmatch(REF, text):
        return ("cell", m[1], int(m[2]))
    if m := re.fullmatch(IMM, text):
        return ("imm", int(m[1]) % P)
    if m := re.fullmatch(r"Deref\((.*)\)", text):
        return ("read", argument(m[1]))
    if m := re.fullmatch(
        r"BinOp\(BinOpOperand \{ op: Add, a: (CellRef .*), b: (.*) \}\)", text
    ):
        return ("sum", ("read", argument(m[1])), argument(m[2]))
    raise Invalid("unsupported hint operand")


def hints(text):
    rows = {}
    require(text[0] == "[" and text[-1] == "]", "bad hint list")
    for part in re.split(r"(?<=\)), (?=\(\d+, )", text[1:-1]):
        m = re.fullmatch(r"\((\d+), \[Core\(Core\((\w+) \{ (.*) \}\)\)\]\)", part)
        require(m is not None and m[2] in FIELDS, "unsupported hint")
        pc, name, rest = int(m[1]), m[2], m[3]
        require(pc not in rows, "duplicate hint")
        keys = FIELDS[name].split()
        args = []
        for key in reversed(keys[1:]):
            rest, val = rest.rsplit(", " + key + ": ", 1)
            args.append(argument(val))
        require(rest.startswith(keys[0] + ": "), "hint schema")
        args.append(argument(rest[len(keys[0]) + 2 :]))
        rows[pc] = (name, *reversed(args))
    return rows


@dataclass(frozen=True, slots=True)
class Instruction:
    flags: int
    dst: int
    lhs: int
    rhs: int
    imm: int | None

    @property
    def length(self):
        return 1 + (self.imm is not None)


def decode(words):
    pc = 0
    result = {}
    while pc < len(words):
        word = words[pc]
        flags = word >> 48
        a, b, c = [(word >> i & 65535) - 32768 for i in (0, 16, 32)]
        code = flags >> 12
        if code == 4:
            require(
                flags & ~(16384 + 2048 + 127) == 0
                and (flags >> 2) & 7 in (0, 1, 2, 4)
                and (flags >> 5) & 3 in (0, 1, 2),
                "unsupported assertion",
            )
        else:
            require(flags in (4356, 8331, 263, 518, 2566, 1031), "unsupported control")
            if flags == 4356:
                require((a, b, c) == (0, 1, 1), "call frame")
            if flags == 8331:
                require((a, b, c) == (-2, -1, -1), "return frame")
            if flags == 263:
                require((a, b, c) == (-1, -1, 1), "jump operands")
            if flags == 1031:
                require((a, b, c) == (-1, -1, 1), "AP operands")
        imm = None
        if flags & 4:
            require(c == 1 and pc + 1 < len(words), "bad immediate")
            imm = words[pc + 1]
        op = Instruction(flags, a, b, c, imm)
        result[pc] = op
        pc += op.length
    for pc, i in result.items():
        if i.flags in (4356, 263, 518, 2566):
            require(pc + i.imm in result, "branch off instruction")
    return result


class Image:
    def __init__(self, data):
        self.words = data["words"]
        self.code = decode(self.words)
        self.hints = hints(data["hints"])
        require(self.hints.keys() <= self.code.keys(), "hint off instruction")


@dataclass(frozen=True)
class Outcome:
    tag: str
    value: int
    gas: int
    reads: int
    checks: tuple
    debits: tuple
    # Each group comparison records the actual start, length and choice.
    groups: tuple


class Machine:
    def __init__(
        self,
        image,
        terms,
        seed,
        gas,
        *,
        origin=13,
        rc=19,
        length=None,
        truth=1,
        fault=None,
    ):
        self.image = image
        self.n = len(terms) if length is None else length
        self.terms = terms
        self.origin = origin
        self.rc = rc
        self.start = Ptr("input", origin)
        self.end = self.start.shift(self.n)
        self.pc = 0
        self.ap = self.fp = 7
        self.stack = dict(
            enumerate(
                (
                    Ptr("rc", rc),
                    gas,
                    self.start,
                    self.end,
                    seed,
                    Ptr("stack", 0),
                    Ptr("halt", 0),
                )
            )
        )
        self.checks = []
        self.reads = 0
        self.steps = 0
        self.truth = truth
        self.fault = fault
        self.visited = set()
        self.witnesses = []
        self.debits = []
        self.groups = []
        self.panic = None
        self.allocated = False
        self.inner = None

    def put(self, pos, val):
        require(pos >= 0, "negative stack slot")
        require(self.stack.setdefault(pos, val) == val, "inconsistent memory")

    def read(self, pos):
        require(pos in self.stack, "missing stack value")
        return self.stack[pos]

    def indirect(self, base, off, dest):
        ptr = self.read(base)
        require(isinstance(ptr, Ptr), "indirect base")
        addr = ptr.shift(off)
        if addr.seg == "input":
            require(
                addr.off == self.origin + self.reads
                and self.reads < min(self.n, len(self.terms)),
                "bad input read",
            )
            self.put(dest, self.terms[self.reads])
            self.reads += 1
        elif addr.seg == "rc":
            require(addr.off == self.rc + len(self.checks), "nonsequential RC write")
            v = self.read(dest)
            require(type(v) is int and 0 <= v < W, "failed RC")
            self.checks.append(v)
        else:
            require(
                addr == Ptr("panic", 0) and self.allocated and self.panic is None,
                "bad panic cell",
            )
            self.panic = self.read(dest)

    def expression(self, expr):
        tag, *args = expr
        if tag == "cell":
            return (self.fp if args[0] == "FP" else self.ap) + args[1]
        if tag == "imm":
            return args[0]
        if tag == "read":
            return self.read(self.expression(args[0]))
        require(tag == "sum", "bad expression")
        return add(self.expression(args[0]), self.expression(args[1]))

    def hint(self, spec):
        tag, *operands = spec
        vals = [self.expression(e) for e in operands]
        pos = len(self.witnesses)
        tweak = self.fault[1] if self.fault and self.fault[0] == pos else None
        self.witnesses.append((self.pc, tag))
        if tag == "AllocSegment":
            require(not self.allocated, "extra segment")
            self.allocated = True
            self.put(vals[0], Ptr("panic", 0))
        elif tag in ("LinearSplit", "DivMod"):
            z, scale, *_, x, y = vals
            a = z // scale
            if tag == "LinearSplit":
                a = min(a, vals[2])
            b = z - a * scale
            if tweak == "x":
                a += 1
            if tweak == "y":
                b += 1
            if tweak == "compensate":
                a -= 1
                b += scale
            self.put(x, a % P)
            self.put(y, b % P)
        else:
            a, b, dst = vals
            if tag == "TestLessThanOrEqualAddress":
                require(
                    isinstance(a, Ptr)
                    and isinstance(b, Ptr)
                    and a.seg == b.seg == "input",
                    "different address segments",
                )
                passed = a.off <= b.off
                self.groups.append(
                    (self.reads, a.off - self.origin, b.off - self.origin, passed)
                )
            elif tag == "TestLessThanOrEqual":
                first = self.ap - (7 if self.fp == self.ap else 5)
                rc, gas, start, end, acc = (self.read(first + i) for i in range(5))
                require(
                    type(a) is type(gas) is type(acc) is int and b == gas,
                    "bad gas or accumulator",
                )
                require(
                    isinstance(rc, Ptr)
                    and rc.seg == "rc"
                    and isinstance(start, Ptr)
                    and start.seg == "input"
                    and end == self.end,
                    "bad live pointers",
                )
                passed = a <= b
                self.debits.append(
                    (
                        a,
                        b,
                        rc.off - self.rc,
                        start.off - self.origin,
                        end.off - self.origin,
                        acc,
                    )
                )
            else:
                passed = a < b
            if tweak == "flip":
                passed = not passed
            flag = self.truth(pos) if callable(self.truth) else self.truth
            require(0 < flag < P, "noncanonical field value")
            self.put(dst, flag if passed else 0)

    def assertion(self, i):
        d = self.fp + i.dst if i.flags & 1 else self.ap + i.dst
        l = self.fp + i.lhs if i.flags & 2 else self.ap + i.lhs
        mode = (i.flags >> 2) & 7
        op = (i.flags >> 5) & 3
        if mode == 0:
            require(op == 0, "double dereference arithmetic")
            self.indirect(l, i.rhs, d)
            return
        r = self.fp + i.rhs if mode == 2 else self.ap + i.rhs
        b = i.imm % P if mode == 1 else self.stack.get(r)
        if op == 0:
            require(b is not None, "missing copy")
            self.put(d, b)
        elif op == 1:
            if l not in self.stack:
                require(b is not None, "underdetermined addition")
                self.put(l, sub(self.read(d), b))
            elif b is None:
                b = sub(self.read(d), self.read(l))
                self.put(r, b)
            self.put(d, add(self.read(l), b))
        else:
            a = self.read(l)
            require(type(a) is type(b) is int, "non-scalar product")
            self.put(d, (a * b) % P)

    def step(self):
        self.steps += 1
        require(self.steps < 600 + 60 * len(self.terms), "execution bound")
        self.visited.add(self.pc)
        require(self.pc in self.image.code, "unknown instruction")
        i = self.image.code[self.pc]
        if self.pc in self.image.hints:
            self.hint(self.image.hints[self.pc])
        op = i.flags
        nxt = self.pc + i.length
        if op == 4356:
            self.put(self.ap, Ptr("stack", self.fp))
            self.put(self.ap + 1, Ptr("code", nxt))
            self.fp = self.ap = self.ap + 2
            nxt = self.pc + i.imm
        elif op == 8331:
            fp = self.read(self.fp - 2)
            pc = self.read(self.fp - 1)
            require(
                isinstance(fp, Ptr) and fp.seg == "stack" and isinstance(pc, Ptr),
                "corrupt frame",
            )
            if fp.off == 7:
                self.inner = tuple(self.read(self.ap + i) for i in range(-6, 0))
            self.fp = fp.off
            if pc == Ptr("halt", 0):
                return False
            require(pc.seg == "code", "corrupt return pc")
            nxt = pc.off
        elif op in (2566, 518):
            if self.read(self.ap + i.dst) != 0:
                nxt = self.pc + i.imm
            self.ap += bool(op & 2048)
        elif op == 263:
            nxt = self.pc + i.imm
        elif op == 1031:
            require(i.imm == 1, "unexpected AP increment")
            self.ap += i.imm
        else:
            self.assertion(i)
            self.ap += bool(op & 2048)
        self.pc = nxt
        return True

    def run(self):
        while self.step():
            pass
        rc, gas, tag, x, y = (self.read(self.ap + i) for i in range(-5, 0))
        require(
            self.fp == 0 and rc == Ptr("rc", self.rc + len(self.checks)),
            "wrong RC result",
        )
        require(type(gas) is int and tag in (0, 1), "return ABI")
        if tag == 0:
            require(x == 0 and self.panic is None and not self.allocated, "bad success")
            require(
                self.inner == (rc, gas, 0, self.end, self.end, y),
                "unfinished cursor or changed value",
            )
            status = "ok"
            value = y
        else:
            require(
                (x, y) == (Ptr("panic", 0), Ptr("panic", 1)) and self.panic is not None,
                "bad panic payload",
            )
            require(self.inner == (rc, gas, 1, 0, x, y), "changed panic")
            status = "panic"
            value = self.panic
        return Outcome(
            status,
            value,
            gas,
            self.reads,
            tuple(self.checks),
            tuple(self.debits),
            tuple(self.groups),
        )
