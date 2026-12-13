"""Check the emitted arithmetic regions and the actual two-test hint contracts."""

from updates import Update

# isort: split
from plan import W
from routing import branch_code, declarations, require, result, wide_hints

CONTROLS = {"early", "late", "rise", "fall", "different", "cancel"}
BRIDGES = {"over", "under", "bridge", "valley"}


def regions(u: Update, changed):
    # End-exclusive source prefixes whose success is proved separately.
    # The third term of fixed is +1 or -1, with an existing trim guard.
    n = len(u.terms)
    if not changed:
        return list(range(1, n + 1))
    if u.kind in ("live", "pause"):
        return [1, 3]
    if u.kind == "fixed":
        return [2, 3, 4]
    return [n]


class Program:
    has_rc = True
    wrap = False

    def __init__(self, u, raw, after):
        self.ex = self
        self.u = u
        self.pair = u.kind == "live"
        self.changed = after and u.kind not in CONTROLS
        self.regions = regions(u, self.changed)
        self.tests = [k for k in self.regions if not (u.kind == "fixed" and k == 3)]
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.payload = len(self.words) - 7
        self.zeros = [pc for pc, i in self.code.items() if i.flags == 518]
        self.sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        self.scale = [pc for pc, i in self.code.items() if i.flags == 18502]
        require(
            len(self.zeros) == int(u.kind in ("pause", "fixed")),
            "unexpected direct guard",
        )
        require(len(self.sites) == 2 * len(self.tests), "wrong signed gate count")
        entries = raw["entries"]
        require(
            entries[0][1:] == [0, 0] and entries[-1][2] == self.payload, "entry points"
        )
        (args, out, ops), *helpers = declarations(raw["sierra"], entries)
        wide = f"i{u.w}"
        require(
            args == ["RangeCheck", wide] + [f"i{u.w // 2}"] * len(u.slots)
            and out == "RangeCheck, " + result(u.w, 1 + int(self.pair)),
            "entry ABI",
        )
        require(len(helpers) == 3 + int(u.kind == "pause"), "unexpected helper")
        op = "sub" if u.sub else "add"
        checked = [s for s in ops if "_overflowing_" in s]
        require(
            checked == [f"{wide}_overflowing_{op}_impl"] * len(self.tests),
            "wrong checked arithmetic",
        )
        bounded = [s.split("<", 1)[0] for s in ops if s.startswith("bounded_int_")]
        expected = []
        if u.kind == "pause":
            expected.append("bounded_int_is_zero")
        if u.kind == "fixed":
            expected.extend(
                [
                    "bounded_int_trim_min" if u.sub else "bounded_int_trim_max",
                    f"bounded_int_{op}",
                ]
            )
        if self.changed:
            if u.kind in BRIDGES:
                expected += ["bounded_int_add"] * len(u.slots)
            elif u.kind != "fixed":
                expected.append("bounded_int_mul")
        require(bounded == expected, f"bounded ops {bounded} != {expected}")
        require(
            len(self.scale) == expected.count("bounded_int_mul"),
            "wrong scaling instruction",
        )
        if self.scale:
            coefficient = self.code[self.scale[0]]
            require(
                (coefficient.dst, coefficient.lhs, coefficient.imm)
                == (0, -3, 2 if self.pair or u.kind == "pause" else len(u.terms)),
                "wrong multiplier",
            )
        require(
            not any(s.startswith("felt252_") for s in ops), "unexpected field operation"
        )
        dst = ("cell", "AP", 0)
        wanted = {self.payload: ("AllocSegment", dst)}
        for ok, high in zip(self.sites[::2], self.sites[1::2], strict=True):
            require(high == ok + 2, "nonadjacent comparison")
            wanted[ok] = (
                "TestLessThan",
                ("sum", ("read", ("cell", "AP", -1)), ("imm", u.h)),
                ("imm", 2 * u.h),
                dst,
            )
            wanted[high] = (
                "TestLessThan",
                ("read", ("cell", "AP", -2)),
                ("imm", W),
                dst,
            )
        require(
            self.hints == wanted and wanted.keys() <= self.code.keys(),
            "wrong witness operands",
        )
