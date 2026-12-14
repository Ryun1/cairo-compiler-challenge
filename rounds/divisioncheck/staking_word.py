"""Execute the complete weighting function from actual class words and hints."""

import random
import sys
from collections import Counter
from itertools import product

from capture_class import HERE, read
from dynamic_window import K, P, R

sys.path.insert(1, str(HERE.parent / "chunkcheck"))
from machine import FIELDS, Instruction, Invalid, Machine, Ptr, require

WEIGHTS = (7_500_000_000, 2_500_000_000)
PINS = {167: 38594, 185: 42080, 219: 47242, 285: 54986, 392: 69572}
ENTRY = PINS[392]


def operand(arg):
    if set(arg) == {"register", "offset"}:
        require(arg["register"] in ("AP", "FP"), "bad register")
        return ("cell", arg["register"], arg["offset"])
    if set(arg) == {"Deref"}:
        return ("read", operand(arg["Deref"]))
    if set(arg) == {"Immediate"}:
        return ("imm", int(arg["Immediate"], 16) % P)
    if set(arg) == {"BinOp"}:
        data = arg["BinOp"]
        require(set(data) == {"a", "b", "op"} and data["op"] == "Add", "expression")
        return ("sum", ("read", operand(data["a"])), operand(data["b"]))
    raise Invalid("unknown operand")


def parse(payload):
    [key] = payload
    require(
        key in ("AllocSegment", "TestLessThan", "TestLessThanOrEqual", "DivMod"),
        "unexpected hint",
    )
    fields = FIELDS[key].split()
    require(set(payload[key]) == set(fields), "missing operand")
    return (key, *(operand(payload[key][k]) for k in fields))


class Program:
    def __init__(self):
        data = read()
        artifact = data["class"]
        words = [int(w, 16) for w in artifact["bytecode"]]
        self.code = {}
        covered = set()
        for index, start in PINS.items():
            require(data["functions"][index][2] == start, "start")
            end = start + artifact["bytecode_segment_lengths"][index]
            covered.update(range(start, end))
            pc = start
            while pc < end:
                flags = words[pc] >> 48
                dst, a, b = [((words[pc] >> k) & 65535) - 32768 for k in (0, 16, 32)]
                imm = words[pc + 1] if flags & 4 else None
                if imm is not None and imm > P // 2:
                    imm -= P
                if flags >> 12 == 4:
                    require(
                        flags & ~(16384 + 2048 + 127) == 0
                        and ((flags >> 2) & 7) in (0, 1, 2, 4)
                        and ((flags >> 5) & 3) != 3,
                        "assert opcode",
                    )
                else:
                    require(
                        flags in (4356, 8331, 263, 518, 519, 2566, 1031),
                        "unknown control",
                    )
                    if flags == 4356:
                        require(
                            (dst, a, b) == (0, 1, 1) and pc + imm in PINS.values(),
                            "panic target",
                        )
                    elif flags == 8331:
                        require((dst, a, b) == (-2, -1, -1), "return")
                    else:
                        require((a, b) == (-1, 1), "control operands")
                if imm is not None:
                    require(b == 1, "immediate offset")
                insn = Instruction(flags, dst, a, b, imm)
                self.code[pc] = insn
                pc += insn.length
            require(pc == end, "bad segment extent")
        self.hints = {}
        for pc, site in artifact["hints"]:
            if pc in covered:
                [spec] = site
                require(pc in self.code and pc not in self.hints, "hint PC")
                self.hints[pc] = parse(spec)


class Execution(Machine):
    def __init__(self, program, args, truth=1, fault=None):
        super().__init__(program, (), 0, 0, truth=truth, fault=fault)
        require(len(args) == 4 and all(0 <= x < R for x in args), "unsigned ABI")
        self.stack = {
            i + 20: v
            for i, v in enumerate(
                (Ptr("rc", self.rc), *args, Ptr("stack", 0), Ptr("halt", 0))
            )
        }
        self.pc = ENTRY
        self.equivalent = False
        self.fp = self.ap = 27

    def step(self):
        op = self.image.code[self.pc]
        if op.flags in (519, 1031):
            self.steps += 1
            self.visited.add(self.pc)
            if self.pc in self.image.hints:
                self.hint(self.image.hints[self.pc])
            if op.flags == 519:
                self.pc += op.imm if self.read(self.fp + op.dst) != 0 else 2
            else:
                require(0 < op.imm <= 40, "AP bump")
                self.ap += op.imm
                self.pc += 2
            return True
        return super().step()

    def hint(self, spec):
        op, *args = spec
        if op == "AllocSegment":
            return super().hint(spec)
        self.witnesses.append((self.pc, op))
        tweak = self.fault[1] if self.fault and self.fault[0] == self.pc else None
        if op == "DivMod":
            n, d, qpos, rpos = map(self.expression, args)
            q, r = divmod(n, d)
            if tweak == "q":
                q += 1
            if tweak == "r":
                r += 1
            if tweak == "compensate":
                q -= 1
                r += d
            if tweak == "negative":
                q += 1
                r -= d
            if tweak == "lift":
                q, r = divmod(n + P, d)
                # Dividing by one lifts the quotient by exactly P, so the
                # resulting memory assignment can be identical.
                self.equivalent = (q % P, r % P) == divmod(n, d)
                require(self.equivalent == (d == 1), "unexpected lift alias")
            self.put(qpos, q % P)
            self.put(rpos, r % P)
        else:
            a, b, dst = map(self.expression, args)
            flag = a < b if op == "TestLessThan" else a <= b
            self.put(dst, self.truth if flag != (tweak == "flip") else 0)

    def result(self):
        while self.step():
            require(self.steps < 600, "runaway")
        rc, tag, lo, hi = [self.read(self.ap + i) for i in range(-4, 0)]
        require(
            self.fp == 0 and rc == Ptr("rc", self.rc + len(self.checks)),
            "return pointers",
        )
        if tag == 0:
            require(lo == 0 and not self.allocated and 0 <= hi < R, "return")
            return hi
        require(
            tag == 1
            and (lo, hi) == (Ptr("panic", 0), Ptr("panic", 1))
            and self.panic is not None,
            "panic",
        )
        return self.panic.to_bytes((self.panic.bit_length() + 7) // 8, "big").decode()


def model(args):
    # Expected outcomes are direct host-language integers. Derive the
    # entire ordered RC sequence separately, including early exits.
    a, b, d, e = args
    rc = []
    if not d:
        return "Division by 0", rc
    value = 0
    for x, z, weight in ((a, d, WEIGHTS[0]), (b, e, WEIGHTS[1])):
        if not z:
            continue
        q, r = divmod(x * weight, z)
        if z < K:
            rc.append(z + R - K)
            hi, rem = divmod(x, z)
            low, tail = divmod(rem * weight, z)
            rc.extend([rem, z - 1 - rem, hi, tail, z - 1 - tail, low])
            require(q == hi * weight + low and r == tail, "two-stage")
            if q >= R:
                head, limb = divmod(q, R)
                rc.extend([head, limb, head + R - (P - 1) // R])
                return "Option::unwrap failed.", rc
            rc.append(q)
        else:
            cap = (R - 1) * weight // K + 1
            rc.extend([z - K, q, r, z - 1 - r, q + R - cap])
        value += q
    rc.append(value % R)
    return ("u128_add Overflow" if value >= R else value), rc


def vectors():
    # Include every denominator split, largest possible arithmetic
    # values and both sides of the narrowing threshold at each scale.
    points = [0, 1, K - 1, K, K + 1, R - 1]
    yield from product((0, 1, R - 1), (0, 1, R - 1), points, points)
    for index, weight in enumerate(WEIGHTS):
        for d in [1, weight - 1, weight, weight + 1, K - 1, K, K + 1, R - 2, R - 1]:
            crossing = (R * d + weight - 1) // weight
            for x in [crossing + j for j in (-2, -1, 0, 1, 2) if 0 <= crossing + j < R]:
                yield (x, 1, d, 1) if index == 0 else (1, x, 1, d)
    rng = random.Random(607)
    for _ in range(256):
        yield (
            rng.randrange(R),
            rng.randrange(R),
            *(rng.randrange(1, rng.choice([K, R])) for _ in range(2)),
        )


def run():
    program = Program()
    seen = set()
    equivalent = 0
    faults = Counter()
    outcomes = Counter()
    for args in vectors():
        expected, checks = model(args)
        nominal = Execution(program, args)
        result = nominal.result()
        require(expected == result, "result or panic drift")
        require(checks == nominal.checks, "RC trace")
        outcomes[result if isinstance(result, str) else "ok"] += 1
        alternate = Execution(program, args, P - 1)
        require(
            alternate.result() == result and alternate.checks == checks,
            "noncanonical selector",
        )
        seen.update(nominal.visited)
        for pc, kind in nominal.witnesses:
            if kind == "AllocSegment":
                continue
            for attack in (
                ("q", "r", "compensate", "negative", "lift")
                if kind == "DivMod"
                else ("flip",)
            ):
                changed = Execution(program, args, P - 1, (pc, attack))
                try:
                    value = changed.result()
                except Invalid as e:
                    require(
                        (pc, kind) in changed.witnesses
                        and str(e) in ("failed RC", "inconsistent memory"),
                        str(e),
                    )
                    faults[attack] += 1
                    continue
                require(
                    attack == "lift" and changed.equivalent, "accepted distinct witness"
                )
                require(
                    value == result
                    and changed.checks == checks
                    and changed.stack == alternate.stack,
                    "changed memory",
                )
                equivalent += 1
    # Only the maximum-high-limb checks and the impossible high-zero
    # contradiction on each failed narrowing edge lack normal encounters.
    # Stake.split_exact proves 0 < hi < H in this arithmetic regime.
    missing = set()
    for start in (69626, 69718):
        for delta, expected in (
            (0, Instruction(0x4024, -3, -1, 1, R - 1)),
            (2, Instruction(0x107, -1, -1, 1, 4)),
            (9, Instruction(0x4027, -1, -1, 1, 1)),
        ):
            require(
                program.code[start + delta] == expected, "unreached instruction changed"
            )
            missing.add(start + delta)
    require(set(program.code) - seen == missing, "unexamined instructions")
    require(
        set(outcomes)
        == {"ok", "Option::unwrap failed.", "Division by 0", "u128_add Overflow"},
        "missing outcome",
    )
    print("equivalent denominator-one lifts", equivalent)
    print("typed calls", sum(outcomes.values()), dict(outcomes))
    print("rejected witnesses", sum(faults.values()), dict(faults))
    print(
        "visited",
        len(seen),
        "of",
        len(program.code),
        "missed",
        sorted(set(program.code) - seen),
    )


if __name__ == "__main__":
    run()
