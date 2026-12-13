"""Verify the complete observed signed status and wrapped result on both paths."""

import argparse
import itertools
import json
import sys
from collections import Counter
from types import SimpleNamespace

import programs
import reject
from programs import HERE

sys.path.insert(1, str(HERE.parent / "signedparamscheck"))
from proofs import check_lines
from routing import branch_code, require

# isort: split
from evaluate import Signed, alternatives
from machine import Invalid, P, Ptr, W, hints

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
    "endpointcheck/Endpoint.lean",
)


class Frame(Signed):
    def run(self):
        while self.step():
            pass
        require(
            self.fp == 0 and not self.reads and not self.debits and not self.allocated,
            "unexpected call effect",
        )
        if self.image.has_rc:
            require(
                self.read(self.ap - 3) == Ptr("rc", self.rc + len(self.checks)),
                "wrong RC",
            )
        else:
            require(not self.checks, "unexpected checks")
        return self.read(self.ap - 2), self.read(self.ap - 1), tuple(self.checks)


def image(kind, k, raw, after):
    require(raw["source"] == programs.program(kind, k, after), "Sierra source drift")
    require(
        len(raw["entries"]) == 1 and raw["entries"][0][1:] == [0, 0], "unexpected entry"
    )
    h = 1 << (k - 1)
    plan = {}
    if not after:
        pc = 3 if kind == "dot" else 1
        dst = ("cell", "AP", 0)
        plan[pc] = (
            "TestLessThan",
            ("sum", ("read", ("cell", "AP", -1)), ("imm", h)),
            ("imm", 2 * h),
            dst,
        )
        plan[pc + 2] = ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst)
    got = {} if raw["hints"] == "[]" else hints(raw["hints"])
    require(got == plan, "predicate inputs")
    return SimpleNamespace(code=branch_code(raw["words"]), hints=got, has_rc=not after)


def values(kind, k):
    h = 1 << (k - 1)
    if kind == "dot":
        n = 1 << (k // 2 - 1)
        yield (7, 5, -13, 17)
        yield from itertools.product((-n, 1 - n, -1, 0, 1, n - 2, n - 1), repeat=4)
    else:
        grid = (
            range(-h, h)
            if k == 8
            else (-h, 1 - h, 2 - h, -1, 0, 1, h - 3, h - 2, h - 1)
        )
        yield from itertools.product(grid, (-1, 0) if "negative" in kind else (0, 1))


def answer(kind, k, row):
    h = 1 << (k - 1)
    if kind == "dot":
        x, y, u, v = row
        z = x * y + u * v
    else:
        p, q = row
        z = p - q if kind in ("dec", "minus_negative") else p + q
    if z >= h:
        require(z == h, "second overflow")
        return (2, (z - 2 * h) % P, (z - h,)), [False, True]
    if z < -h:
        require(z == -h - 1, "second underflow")
        return (1, (z + 2 * h) % P, (z + W + h,)), [False, False]
    return (0, z % P, (z + h,) if k == 128 else (z + h, z + W - h)), [True]


def compare(kind, k, old, new):
    a = image(kind, k, old, False)
    b = image(kind, k, new, True)
    counts = Counter()
    seen = [set(), set()]
    samples = {}
    for i, row in enumerate(values(kind, k)):
        expected, bits = answer(kind, k, row)
        va, vb = Frame(a, row), Frame(b, row)
        left, right = va.run(), vb.run()
        require(
            left == expected and va.bits == bits and right == (*expected[:2], ()),
            "wrong status, wrap or RC",
        )
        tag = left[0]
        samples.setdefault(tag, (va.steps, vb.steps, len(left[2]), len(right[2])))
        counts[("normal", "below", "above")[tag]] += 1
        counts["pairs"] += 1
        if i % 37 == 0 or tag:
            require(Frame(a, row, P - 1).run() == left, "nonbinary control")
            for edit in alternatives(bits):
                try:
                    Frame(a, row, P - 1, edit).run()
                except Invalid as err:
                    require(str(err) == "failed RC", "unrelated failure")
                    counts["bad_flags"] += 1
                else:
                    raise ValueError("wrong path admitted")
        seen[0].update(va.visited)
        seen[1].update(vb.visited)
        if tag:
            for offset in (1, 3):
                words = new["words"].copy()
                pc = next(pc for pc, op in b.code.items() if op.flags == 518)
                words[pc + 2 + offset] += 1
                altered = SimpleNamespace(
                    code=branch_code(words), hints={}, has_rc=False
                )
                require(
                    Frame(altered, row).run()[:2] != expected[:2],
                    "wrong exceptional result survived",
                )
                counts["status_or_wrap_edit"] += 1
    require(seen[1] == set(b.code), "trim path gap")
    require(
        samples.keys() == {0, 1 if kind in ("dec", "plus_negative") else 2},
        "endpoint gap",
    )
    counts["visited_A"] = len(seen[0])
    counts["instructions_A"] = len(a.code)
    counts["instructions_B"] = len(b.code)
    return counts, samples


def main(d, invalid):
    require(d["revision"] == programs.PIN and d["order"] == "ABBA", "wrong toolchain")
    require(
        invalid["cli"] == d["cli"] and invalid["inputs"] == reject.cases(),
        "negative control drift",
    )
    require(
        invalid["errors"].keys() == reject.cases().keys()
        and all(
            "Could not specialize libfunc `upcast`" in e
            for e in invalid["errors"].values()
        ),
        "incorrect rejection",
    )
    total = Counter()
    lines = [(HERE.parent / f).read_text() for f in FILES] + ["open Endpoint"]
    names = {f"Endpoint.{s}" for s in ("oneBit", "dot", "test", "wrapped")}
    for kind, k in programs.cases():
        key = f"{kind}_{k}"
        a, b = (d["images"][arm][key] for arm in "AB")
        counts, samples = compare(kind, k, a, b)
        print(key, (len(a["words"]), len(b["words"])), samples, flush=True)
        total.update(counts)
        dot = str(kind == "dot").lower()
        sub = str(kind in ("dec", "minus_negative")).lower()
        upper = str(kind not in ("dec", "plus_negative")).lower()
        h = 1 << (k - 1)
        for arm, expr, raw in [
            ("A", f"prior {dot} {sub} {h}", a),
            ("B", f"candidate {dot} {sub} {upper} {h}", b),
        ]:
            name = f"template_{key}_{arm}"
            names.add(name)
            lines.append(
                f"theorem {name} : {expr} = {raw['words']} := by decide +kernel\n#print axioms {name}"
            )
            total["templates"] += 1
    check_lines("\n".join(lines) + "\n", names)
    print(dict(sorted(total.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = json.loads(programs.SNAP.read_text())
    negative = json.loads(reject.OUT.read_text())
    main(data, negative)
    if args.rebuild:
        fresh = programs.build()
        for key in ("images", "libs", "cli", "revision"):
            require(fresh[key] == data[key], "rebuild drift " + key)
        require(negative == reject.run(), "rejection drift")
