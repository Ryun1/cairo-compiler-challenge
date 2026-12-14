"""Generate candidate affine decision trees for independent Lean replay.

This is a proposal generator. It intentionally follows even impossible
branches, so it supplies no evidence until the two kernel checks succeed.
"""

from itertools import product

from joins import require
from observations import replay

# isort: split
from paths_order import Guard

P = replay.P
BASIS = ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))


class NeedBit(Exception):
    pass


class Probe(replay.Runner):
    def __init__(self, f, row, bits):
        super().__init__(f, row)
        self.pc = f.pc
        self.choices = iter(bits)

    def choose(self, kind, value):
        try:
            return next(self.choices)
        except StopIteration as exc:
            raise NeedBit(kind, value, self.pc) from exc

    def hint(self, spec):
        if spec[0] == "AllocSegment":
            return super().hint(spec)
        require(spec[0] == "TestLessThan", "unsupported hint")
        left, limit, target = map(self.expression, spec[1:])
        require(limit == 1 << int(self.image.args[0][1:]), "not a comparison")
        self.put(target, int(self.choose("-", left)))

    def step(self):
        i = self.image.code[self.pc]
        if i.flags != 518 or self.segments:
            return super().step()
        require(self.pc not in self.image.hints and i.imm >= 2, "unsupported selector")
        jump = self.choose("=", self.read(self.ap + i.dst))
        self.pc += i.imm if jump else i.length
        return True

    def indirect(self, base, off, dest):
        # Specializing a path at a basis point need not satisfy its
        # guard. Actual RC admissibility is a separate kernel check.
        addr = self.read(base)
        if isinstance(addr, replay.Ptr) and addr.seg == "rc":
            require(addr.off + off == self.rc + len(self.checks), "cursor drift")
            self.checks.append(self.read(dest))
        else:
            super().indirect(base, off, dest)


def probe(f, row, bits):
    vm = Probe(f, row, bits)
    try:
        error, values, logs = vm.run()
        require(next(vm.choices, None) is None, "unused branches")
        if error is not None:
            return (
                "fault",
                error.to_bytes((error.bit_length() + 7) // 8, "big").decode("ascii"),
            )
        return ("done", values, logs)
    except NeedBit as exc:
        return exc.args


def comparison(values, kind):
    for x, y in product(range(3), repeat=2):
        tests = tuple((row[x] - row[y]) % P for row in BASIS)
        if tests == values:
            return "abc"[x] + kind + "abc"[y]
    raise ValueError(("non-comparison", values))


def cell(values):
    if len(set(values)) == 1:
        require(0 <= values[0] < 128, "unknown constant")
        return values[0]
    for i, v in enumerate(zip(*BASIS, strict=True)):
        if values == v:
            return "abc"[i]
    raise ValueError(("non-selector result", values))


def tree(f, bits=()):
    require(len(bits) < 12, "too many comparisons")
    rows = [probe(f, row, bits) for row in BASIS]
    tag = rows[0][0]
    require(all(r[0] == tag for r in rows), "inconsistent shape")
    if tag in ("-", "="):
        require(len({r[2] for r in rows}) == 1, "different terminals")
        op = comparison(tuple(r[1] for r in rows), tag)
        return Guard(op, tree(f, bits + (True,)), tree(f, bits + (False,)))
    if tag == "fault":
        require(len(set(rows)) == 1 and rows[0][1].isidentifier(), "unknown payload")
        return rows[0][1]
    result = tuple(cell(xs) for xs in zip(*(r[1] for r in rows), strict=True))
    if any(r[2] for r in rows):
        require(all(r[2] == ((r[1][1],),) for r in rows), "unexpected log")
    return result if len(result) > 1 else result[0]
