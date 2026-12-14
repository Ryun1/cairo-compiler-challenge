"""Concretely replay class words with alternate witnesses at both placements."""

from collections import Counter
from itertools import product
from random import Random

from prove_full import artifacts, routes

# isort: split
from staking_word import (
    Execution,
    Instruction,
    Invalid,
    K,
    Machine,
    P,
    Ptr,
    R,
    parse,
    require,
)

C = 1 << 96
H = (P - 1) // R


class Program:
    def __init__(self, record, name, index):
        selected = routes(record, name, index)[0]
        self.entry = record["functions"][index][2]
        self.code = {}
        self.hints = {}
        for start, words in selected.segments.items():
            pos = 0
            while pos < len(words):
                bits = words[pos]
                flags = bits >> 48
                dst, a, b = [((bits >> k) & 65535) - 32768 for k in (0, 16, 32)]
                imm = words[pos + 1] if flags & 4 else None
                if imm is not None:
                    require(b == 1, "bad literal offset")
                    if imm > P // 2:
                        imm -= P
                if flags >> 12 == 4:
                    require(
                        flags & ~(16384 + 2048 + 127) == 0
                        and ((flags >> 2) & 7) in (0, 1, 2, 4)
                        and ((flags >> 5) & 3) != 3,
                        "assert opcode",
                    )
                elif flags == 4356:
                    require(
                        (dst, a, b) == (0, 1, 1)
                        and start + pos + imm in selected.segments,
                        "bad call",
                    )
                elif flags == 8331:
                    require((dst, a, b) == (-2, -1, -1), "bad return")
                else:
                    require(
                        flags in (263, 518, 519, 2566, 1031) and (a, b) == (-1, 1),
                        "bad control",
                    )
                insn = Instruction(flags, dst, a, b, imm)
                self.code[start + pos] = insn
                pos += insn.length
        for pc, hints in record["class"]["hints"]:
            if selected.contains(pc):
                [hint] = hints
                require(pc in self.code and pc not in self.hints, "hint PC")
                self.hints[pc] = parse(hint)
        require(len(self.hints) == 16, "missing hints")


class Call(Execution):
    def __init__(self, program, args, truth=1, fault=None):
        Machine.__init__(self, program, (), 0, 0, truth=truth, fault=fault)
        require(len(args) == 3 and all(0 <= x < R for x in args), "unsigned ABI")
        self.stack = dict(
            enumerate((Ptr("rc", self.rc), *args, Ptr("stack", 0), Ptr("halt", 0)), 20)
        )
        self.pc = program.entry
        self.fp = self.ap = 26
        self.equivalent = False

    def result(self):
        while self.step():
            require(self.steps < 260, "runaway")
        rc, status, tag, v = [self.read(self.ap + i) for i in range(-4, 0)]
        require(
            self.fp == 0
            and self.ap == 67
            and rc == Ptr("rc", self.rc + len(self.checks)),
            "pointers",
        )
        if status == 0:
            require(not self.allocated and self.panic is None, "extra panic")
            require((tag, v) == (1, 0) or (tag == 0 and 0 <= v < R), "option")
            return None if tag else v
        require(
            status == 1
            and self.allocated
            and (tag, v) == (Ptr("panic", 0), Ptr("panic", 1)),
            "panic packet",
        )
        return self.panic.to_bytes((self.panic.bit_length() + 7) // 8, "big").decode()


def vectors():
    yield from product(
        (0, 1, K - 1, K, K + 1, R - 1),
        (0, 1, K, K + 1, R - 2, R - 1),
        (0, 1, 2, K - 1, K, K + 1, C - 1, C, C + 1, R - 1),
    )
    # Cross the initial narrowing, the true quotient boundary, and the
    # internal quotient-vs-divisor threshold, with a carry on either side.
    for y in (1, 3, K, K + 1, C - 1, C, C + 1, H - 1, R - 2, R - 1):
        for d in (1, K - 1, K, K + 1, C - 1, C, C + 1, R - 1):
            for threshold in (R * K, R * d, K * C * d, P):
                first = (threshold + y - 1) // y
                for x in (first - 1, first, first + 1):
                    if x < R:
                        yield x, y, d
    rng = Random(5719)
    for _ in range(160):
        yield (
            rng.randrange(R),
            rng.randrange(R),
            rng.randrange(1, rng.choice((K, C, R))),
        )


def model(args, flip=None):
    """Predict result using an unbounded product and the entire RC tape."""
    x, y, d = args
    rc = []
    if not d:
        return "Division by 0", rc
    product = x * y
    q = product // d
    result = None if q >= R else q
    high, low = divmod(product, K)
    for n in (x, (x % K) * y):
        digit, r = divmod(n, K)
        rc.extend((r, r + R - K, digit))

    def narrow(v):
        if v < R:
            rc.append(v)
        else:
            head, tail = divmod(v, R)
            require(0 < head < H, "unexpected head")
            rc.extend((head, tail, head + R - H))

    if d < K:
        rc.append(d + R - K)
        narrow(high)
        if high >= R:
            require(result is None, "insufficient overflow guard")
            return result, rc
    else:
        rc.append(d - K)
    for pos, n in ((138, high), (158, (high % d) * K + low)):
        digit, r = divmod(n, d)
        rc.extend((r, d - 1 - r, digit) if d < K else (digit, r, d - 1 - r))
        if d >= K:
            v = digit if (digit < C) != (flip == pos) else d
            if v >= C:
                require(pos == flip, "bad ordinary branch")
                return result, None
            rc.append(v + R - C)
    narrow(q)
    return result, rc


def pilot(name, program):
    counts = Counter()
    rejects = Counter()
    visited = set()
    alternate = set()
    for args in dict.fromkeys(vectors()):
        result, checks = model(args)
        baseline = Call(program, args)
        require(
            baseline.result() == result and baseline.checks == checks, "honest mismatch"
        )
        visited.update(baseline.visited)
        other = Call(program, args, P - 1)
        require(
            other.result() == result and other.checks == checks, "noncanonical flag"
        )
        counts[len(checks)] += 1
        if args[0] * args[1] >= P and args[2]:
            counts["large"] += 1
        for pc, kind in baseline.witnesses:
            if kind == "AllocSegment":
                continue
            for attack in (
                ("q", "r", "compensate", "negative", "lift")
                if kind == "DivMod"
                else ("flip",)
            ):
                changed = Call(program, args, P - 1, (pc, attack))
                offset = pc - program.entry
                alt = None
                if attack == "flip" and offset in (138, 158):
                    _, alt = model(args, offset)
                try:
                    got = changed.result()
                except Invalid as error:
                    require(
                        alt is None
                        and not changed.equivalent
                        and (pc, kind) in changed.witnesses
                        and str(error) in ("failed RC", "inconsistent memory"),
                        str(error),
                    )
                    rejects[attack] += 1
                    continue
                require(got == result, "changed value")
                if changed.equivalent:
                    require(
                        attack == "lift"
                        and changed.stack == other.stack
                        and changed.checks == checks,
                        "lift",
                    )
                    counts["alias"] += 1
                else:
                    require(
                        alt is not None and changed.checks == alt,
                        "accepted distinct witness",
                    )
                    counts["valid alternatives"] += 1
                    alternate.update(changed.visited)
    missing = sorted(pc - program.entry for pc in set(program.code) - visited)
    # A second digit is always below K, so the compiler's split hint
    # never selects the divisor arm. A legal alternative can select it.
    extra = {pc - program.entry for pc in alternate - visited}
    require(extra == {160, 162}, "changed branch coverage")
    unreachable = set()
    for pos in (54, 99, 183):
        for delta, insn in (
            (0, Instruction(16420, -3, -1, 1, R - 1)),
            (2, Instruction(263, -1, -1, 1, 4)),
            (9, Instruction(16423, -1, -1, 1, 1)),
        ):
            require(program.code[pos + delta + program.entry] == insn, "unreached cast")
            unreachable.add(pos + delta)
    require(unreachable | extra == set(missing), "unclassified opcode")
    require(
        {k for k in counts if type(k) is int} == {0, 10, 15, 16, 17, 18},
        "missing arithmetic path",
    )
    require(
        all(counts[k] > 0 for k in ("alias", "large", "valid alternatives")),
        "weak corpus",
    )
    print(
        name,
        dict(counts),
        dict(rejects),
        sum(rejects.values()),
        len(visited),
        len(program.code),
        missing,
    )
    return counts, rejects, missing


def main():
    stake, pool, _ = artifacts()
    a = pilot("staking", Program(stake, "staking", 396))
    b = pilot("pool", Program(pool, "pool", 180))
    require(a == b, "placements disagree")


if __name__ == "__main__":
    main()
