"""Independent actual-word execution for accepted scaled operations and hostile hints."""

import argparse
from collections import Counter

from check_ratios import CASES, HERE, MODULE, SUITE, image, jobs, load, verify
from ratios import K, R
from windows import extract, test

# isort: split
from machine import Instruction, Invalid, Machine, P, Ptr, require


class Program:
    def __init__(self, raw):
        self.code = {}
        self.hints = {}
        self.entries = {}
        for name, c, words, start, meta, helper in extract(raw):
            test(c, words, start, meta, helper)
            self.entries[name] = start
            self.hints.update(meta)
            i = 0
            while i < len(words):
                w = words[i]
                flags = w >> 48
                insn = Instruction(
                    flags,
                    *[((w >> k) & 65535) - 32768 for k in (0, 16, 32)],
                    words[i + 1] if flags & 4 else None,
                )
                require(start + i not in self.code, "overlap")
                self.code[start + i] = insn
                i += insn.length
            require(i == len(words), "end of body")


class Run(Machine):
    def __init__(self, program, job, truth=1, fault=None):
        super().__init__(program, (), 0, 0, truth=truth, fault=fault)
        self.pc = program.entries[job["method"]]
        self.case = CASES[job["method"]]
        vals = (Ptr("rc", self.rc), *job["args"], Ptr("stack", 0), Ptr("halt", 0))
        self.ap = self.fp = len(vals)
        self.stack = dict(enumerate(vals))

    def step(self):
        i = self.image.code[self.pc]
        if i.flags == 1031 and i.imm != 1:
            require(
                self.pc not in self.image.hints and 1 < i.imm < 16, "invalid AP padding"
            )
            self.steps += 1
            self.visited.add(self.pc)
            self.ap += i.imm
            self.pc += 2
            return True
        return super().step()

    def hint(self, spec):
        op, *args = spec
        pc = self.pc
        if op == "AllocSegment":
            return super().hint(spec)
        self.witnesses.append((pc, op))
        tweak = self.fault[1] if self.fault and pc == self.fault[0] else None
        if op == "TestLessThanOrEqual":
            a, b, dst = map(self.expression, args)
            flag = (a <= b) != (tweak == "flip")
            self.put(dst, self.truth if flag else 0)
            return
        require(op == "DivMod", "unrecognized hint")
        n, d, left, right = map(self.expression, args)
        q, r = divmod(n, d)
        if tweak == "q":
            q += 1
        elif tweak == "r":
            r += 1
        elif tweak == "large-rem":
            q -= 1
            r += d
        elif tweak == "negative-rem":
            q += 1
            r -= d
        elif tweak == "lift":
            q, r = divmod(n + P, d)
        self.put(left, q % P)
        self.put(right, r % P)

    def result(self):
        while self.step():
            pass
        base, tag, a, b = [self.read(self.ap + i) for i in range(-4, 0)]
        require(
            self.fp == 0 and base == Ptr("rc", self.rc + len(self.checks)),
            "bad return pointers",
        )
        if tag == 1:
            require((a, b) == (Ptr("panic", 0), Ptr("panic", 1)), "bad panic span")
            require(self.panic is not None, "missing panic payload")
            return {"panic": [self.panic]}
        require(tag == 0 and self.panic is None, "bad panic tag")
        if self.case.mode == "branch":
            require(a == 0 and 0 <= b < R, "bad scalar")
            return {"ok": b}
        require((a == 1 and b == 0) or (a == 0 and 0 <= b < R), "bad option")
        return {"ok": None if a else b}


def expected_checks(c, args):
    vals = list(args)
    if c.reverse:
        vals.reverse()
    x = vals[0]
    if c.mode == "prefix":
        x += 1
        if x == R:
            return []
    y = vals[1] if c.constant is None else c.constant
    n = x * y + (c.divisor - 1 if c.up else 0)

    def checked(t, d):
        q, r = divmod(t, d)
        return q, r, [r, r + R - d, q]

    if c.stages == 1:
        return checked(n, c.divisor)[2]
    h, r, data = checked(n, c.divisor * K)
    if h >= K:
        return data + [h - K]
    return data + [h + R - K] + checked(r, c.divisor)[2]


def replay(sample=False):
    data = SUITE.read()
    program = Program(image(data, "B", MODULE))
    outcomes = load(HERE / "observations.json.gz")
    seen = set()
    stats = Counter()
    for job, expected, _, actual in verify(data, list(jobs()), outcomes):
        c = CASES[job["method"]]
        if not c.stages:
            continue
        if sample and int(job["id"].split(".")[1]) not in (0, 40):
            continue
        vm = Run(program, job)
        require(vm.result() == expected, "unexpected raw return")
        require(vm.steps == actual["steps"], "independent step mismatch")
        require(vm.checks == expected_checks(c, job["args"]), "wrong RC sequence")
        require(len(vm.checks) == actual.get("range_check", 0), "inconsistent RC count")
        seen.update(vm.visited)
        stats["calls"] += 1
        alt = Run(program, job, P - 1)
        require(
            alt.result() == expected
            and alt.checks == vm.checks
            and alt.steps == vm.steps,
            "different nonzero selector changed behavior",
        )
        for pc, op in vm.witnesses:
            if op == "AllocSegment":
                continue
            changes = (
                ("flip",)
                if op == "TestLessThanOrEqual"
                else ("q", "r", "large-rem", "negative-rem", "lift")
            )
            for change in changes:
                attempt = Run(program, job, P - 1, (pc, change))
                try:
                    attempt.result()
                except Invalid as rejected:
                    require(
                        str(rejected) in ("failed RC", "inconsistent memory"),
                        str(rejected),
                    )
                    require((pc, op) in attempt.witnesses, "missed witness")
                    stats[change] += 1
                    continue
                raise RuntimeError(f"accepted {job['id']} at {pc} with {change}")
    if not sample:
        untouched = set()
        for name, case in CASES.items():
            if case.stages == 1 and case.mode == "branch":
                require(
                    case.rate_max < case.divisor, "downstream failure may be reachable"
                )
                start = program.entries[name]
                # The conditional skips a six-instruction overflow handler.
                guard = start + 11 + 2 * int(case.up)
                jump = program.code[guard]
                require(jump.flags == 518, "missing downstream test")
                untouched.update(
                    pc for pc in program.code if guard < pc < guard + jump.imm
                )
        require(program.code.keys() - seen == untouched, "unexpected unexecuted code")
    print("instructions visited", len(seen), "of", len(program.code))
    print("hostile witnesses", dict(stats))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sample", action="store_true")
    replay(cli.parse_args().sample)
