"""Check the entire candidate instruction and hint layout over the supported wrapper language.

A local offset names the cell allocated at that AP position. Recompute
every relative reference and jump displacement, including the branches
which the recorded inputs might never reach.
"""

import re
from dataclasses import dataclass

from check_ratios import CASES, method
from ratios import OVERFLOW, K, R

# isort: split
from machine import P, hints, require

EQ = 1 << 14
INC = 1 << 11
ADD = 1 << 5
MUL = 1 << 6
IMM, FP, AP = 4, 8, 16


def field(n):
    require(-32768 <= n < 32768, "offset exceeds signed 16 bits")
    return n + 32768


def op(flags, dst, a, b):
    return flags << 48 | field(b) << 32 | field(a) << 16 | field(dst)


def cell(i):
    return ("cell", "AP", i)


@dataclass(frozen=True)
class Window:
    ptr: int
    index: int
    lhs: int
    divisor: int
    pc: int
    body: tuple[int, ...]

    def lean(self):
        ref = f"ap ({self.lhs})"
        hint = f"⟨{self.pc},{ref},{self.divisor},ap 0,ap 1⟩"
        return f"⟨⟨true,{self.ptr}⟩,{self.index},{ref},{self.divisor},{self.pc},{hint},{list(self.body)}⟩"


@dataclass(frozen=True)
class Cast:
    ptr: int
    pc: int
    alternate: int
    body: tuple[int, ...]

    def lean(self):
        return f"{self.pc} {self.alternate} ⟨true,{self.ptr}⟩ 3 {list(self.body)}"


class Reader:
    def __init__(self, words, offset, metadata, helper):
        self.words = words
        self.offset = offset
        self.meta = metadata.copy()
        self.helper = helper
        self.sites = []
        self.pc = self.ap = 0

    def take(self):
        require(self.pc < len(self.words), "truncated code")
        word = self.words[self.pc]
        self.pc += 1
        require(type(word) is int and word >= 0, "malformed word")
        return word

    def check(self, flags, dst, a, b, imm=None):
        require(
            self.take() == op(flags, dst, a, b), f"opcode or address at {self.pc - 1}"
        )
        if imm is not None:
            require(self.take() == imm, f"literal at {self.pc - 1}")
        previous = self.ap
        self.ap += int(bool(flags & INC))
        return previous

    def hint(self, *args):
        require(self.meta.pop(self.pc + self.offset, None) == args, "wrong hint or PC")

    def jump(self, advance=False, always=False):
        addr = self.pc
        flags = 263 if always else (2566 if advance else 518)
        self.check(flags, 0 if advance else -1, -1, 1)
        return addr + self.take()

    def reach(self, pc):
        require(self.pc == pc, "wrong branch displacement")

    def bump(self, k):
        if k:
            self.check(1031, -1, -1, 1, k)
            self.ap += k

    def ret(self):
        self.check(8331, -2, -1, -1)

    def literal(self, k):
        self.check(EQ + INC + 2 + IMM, 0, -1, 1, k)

    def from_ap(self, src):
        self.check(EQ + INC + 2 + AP, 0, -1, src - self.ap)

    def output(self, used, panic):
        if used:
            self.check(EQ + INC + 2 + ADD + IMM, 0, self.ptr, 1, used)
        else:
            self.check(EQ + INC + 2 + FP, 0, -1, self.ptr)
        self.literal(int(panic))

    def checked_increment(self, src, frame, used, pad, skip):
        # CASM constrains v = flag + (R - 1). Thus flag is zero iff
        # v is at the unsigned maximum. The ordinary hint is unnecessary.
        self.check(
            EQ + INC + ADD + IMM + int(frame),
            src if frame else src - self.ap,
            0,
            1,
            R - 1,
        )
        dest = self.jump()
        prior = self.ap
        self.bump(pad)
        self.check(4356, 0, 1, 1, self.helper - (self.offset + self.pc))
        self.ap += 8  # nested helper frame, constant and fresh segment
        self.output(used, True)
        packet = self.ap - 4
        self.from_ap(packet)
        self.from_ap(packet + 1)
        self.ret()
        failure = self.ap
        self.reach(dest)
        self.ap = prior
        self.bump(skip)
        if used:
            self.output(used, False)
            self.literal(0)
        value = self.check(
            EQ + INC + ADD + IMM + 2 * int(frame),
            0,
            src if frame else src - self.ap,
            1,
            1,
        )
        return value, failure

    def numerator(self, c):
        failed = None
        if c.constant is not None:
            self.ptr = -4
            z = self.check(EQ + INC + MUL + IMM + 2, 0, -3, 1, c.constant)
        else:
            self.ptr = -5
            if c.mode == "prefix":
                v, failed = self.checked_increment(
                    -4,
                    True,
                    0,
                    5 + int(c.up) if c.stages == 2 else 0,
                    2 - int(c.up) if c.stages == 1 else 0,
                )
                z = self.check(EQ + INC + MUL + FP, 0, v - self.ap, -3)
            else:
                x, y = (-3, -4) if c.reverse else (-4, -3)
                z = self.check(EQ + INC + MUL + FP + 2, 0, x, y)
        if c.up:
            z = self.check(EQ + INC + ADD + IMM, 0, z - self.ap, 1, c.divisor - 1)
        return z, failed

    def divide(self, n, d, index):
        require(1 < d < 1 << 122 and n < self.ap, "unsupported division")
        start = self.pc
        q = self.ap
        r, shift, prod = q + 1, q + 2, q + 3
        self.hint("DivMod", ("read", cell(n - q)), ("imm", d), cell(0), cell(1))
        self.check(EQ + INC + 2, r - self.ap, self.ptr, index)
        self.check(EQ + INC + ADD + IMM, shift - self.ap, r - self.ap, 1, R - d)
        self.check(EQ + INC + 2, shift - self.ap, self.ptr, index + 1)
        self.check(EQ + INC + 2, q - self.ap, self.ptr, index + 2)
        self.check(EQ + MUL + IMM, prod - self.ap, q - self.ap, 1, d)
        self.check(EQ + ADD + AP, n - self.ap, prod - self.ap, r - self.ap)
        self.sites.append(
            Window(
                self.ptr,
                index,
                n - q,
                d,
                self.offset + start,
                tuple(self.words[start : self.pc]),
            )
        )
        return q, r

    def high_choice(self, high):
        start = self.pc
        require(high == self.ap - 4, "wrong high limb")
        self.hint(
            "TestLessThanOrEqual",
            ("imm", R),
            ("sum", ("read", cell(high - self.ap)), ("imm", P - K)),
            cell(0),
        )
        small = self.jump(advance=True)
        prior = self.ap
        # Failure is proved by high = mark + K for a fresh RC mark.
        mark = self.check(EQ + INC + ADD + IMM, high - self.ap, 0, 1, K)
        self.check(EQ + 2, mark - self.ap, self.ptr, 3)
        skip = self.jump(always=True)
        self.reach(small)
        self.ap = prior
        # A success must range-check this shifted cell even when a
        # malicious flag differs from the honest hint.
        mark = self.check(EQ + INC + ADD + IMM, 0, high - self.ap, 1, R - K)
        self.check(EQ + 2, mark - self.ap, self.ptr, 3)
        self.sites.append(
            Cast(
                self.ptr,
                self.offset + start,
                self.offset + skip,
                tuple(self.words[start : self.pc]),
            )
        )
        return skip, self.ap

    def route(self, case):
        n, prefix_failure = self.numerator(case)
        d = case.divisor
        require(case.stages in (1, 2), "control case")
        branch = case.mode == "branch"
        single = case.stages == 1
        if single:
            result, _ = self.divide(n, d, 0)
            used = 3
        else:
            high, rest = self.divide(n, d * K, 0)
            skip, failed = self.high_choice(high)
            low, _ = self.divide(rest, d, 4)
            weighted = self.check(EQ + INC + MUL + IMM, 0, high - self.ap, 1, K)
            used = 7
        if branch:
            if not single:
                result = self.check(
                    EQ + INC + ADD + AP, 0, weighted - self.ap, low - self.ap
                )
            _, failure = self.checked_increment(result, False, used, 0, 8)
            require(failure == self.ap, "downstream AP mismatch")
        else:
            self.output(used, False)
            self.literal(0)
            if single:
                self.from_ap(result)
            else:
                self.check(EQ + INC + ADD + AP, 0, weighted - self.ap, low - self.ap)
        self.ret()
        end = self.ap
        if prefix_failure is not None:
            require(prefix_failure == end, "early fault AP mismatch")
        if not single:
            self.reach(skip)
            self.ap = failed
            self.bump(15 if branch else 5)
            self.output(4, False)
            self.literal(0 if branch else 1)
            self.literal(7 if branch else 0)
            self.ret()
            require(end == self.ap, "narrowing failure AP mismatch")
        require(self.pc == len(self.words) and not self.meta, "extra code or hint")
        return self.sites

    def panic(self):
        self.literal(OVERFLOW["panic"][0])
        self.check(4356, 0, 1, 1, 3)
        self.ret()
        self.hint("AllocSegment", cell(0))
        self.bump(1)
        self.check(EQ + 1, -3, -1, 0)
        self.from_ap(self.ap - 1)
        self.check(EQ + INC + ADD + IMM, 0, -2, 1, 1)
        self.ret()
        require(
            self.pc == len(self.words) and not self.meta, "bad shared panic payload"
        )


def extract(raw):
    chunks = {}
    for part in re.split(r"(?<=\)), (?=\(\d+, )", raw["hints"][1:-1]):
        m = re.match(r"^\((\d+), ", part)
        require(
            m is not None and int(m[1]) not in chunks, "malformed or duplicate hint"
        )
        chunks[int(m[1])] = part

    def region(i, j):
        return hints(
            "[" + ", ".join(part for pc, part in chunks.items() if i <= pc < j) + "]"
        )

    words = raw["words"]
    helper = len(words) - 12
    require(
        [e[2] for e in raw["entries"]][-2:] == [helper, helper + 5],
        "panic entry locations",
    )
    yield "panic", None, words[helper:], helper, region(helper, len(words)), helper
    for name, case in CASES.items():
        if case.stages:
            i, j = method(raw, name)
            yield name, case, words[i:j], i, region(i, j), helper


def test(case, words, offset, meta, helper):
    reader = Reader(words, offset, meta, helper)
    if case is None:
        reader.panic()
        return []
    return reader.route(case)
