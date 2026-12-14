"""Distinct and shared immutable amounts with identical u8 domains."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "rebalancecheck"))
import capture_cost as earlier

Case = earlier.accounts.Case

# Positive source families all have every signed prefix between zero and
# the terminal value. A singleton byte ranges over both endpoints.
POSITIVE = {
    "reverse": "+a -a +a",
    "refund": "-a +a -a",
    "fee": "+a +b -a +42 -b +a +b",
    "charge": "-a -b +a -42 +b -a -b",
    "twice": "+a +b -a +b +a",
    "mirror": "-b -a +b -a -b",
    "cap": "+a -a +255",
    "same": "+a -a +255",
}
NEGATIVE = {
    "other": "+a -b +a",
    "trough": "-a +b -a",
    "peak": "+a -a +b",
    "overshoot": "+a +b -b +a",
    "swapped": "+a +b -a +42 -b +a +a",
    "almost": "+a -a +254",
    "labels": "+a -a +255",
    "live": "+a -a +255",
    "log": "+a -a +255",
    "partial": "+a +b -a +b +a",
}


def groups():
    modules = {}
    for width in (16, 32, 64, 128):
        for signed in (True, False):
            terms = {
                name: tuple(text.split())
                for name, text in {**POSITIVE, **NEGATIVE}.items()
            }
            if width in (16, 128):
                terms.update(
                    {f"set{n}": (("+a", "-a") * 16 + ("+a",))[:n] for n in (31, 33)}
                )
                terms["set32"] = ("+a", "-a") * 15 + ("+a", "+b")
            cases = [Case(name, signed, width, steps) for name, steps in terms.items()]
            modules["escrow_" + cases[0].ty] = cases
    return modules


def sources(extended=False):
    return {
        key: "use core::num::traits::{CheckedAdd,CheckedSub};\n"
        + "\n".join(c.source() for c in cases)
        for key, cases in (more() if extended else groups()).items()
    }


class Routed(Case):
    def tag(self, i):
        if self.terms[i - 1][0] == "-":
            return "returned"
        return "first" if self.name == "different" and i == 1 else "paid"

    def source(self):
        lines = [
            f"pub fn {self.key}(base:{self.ty},a0:u8,b0:u8)->{self.ty}{{",
            f"    let a:{self.ty}=a0.into();",
            f"    let b:{self.ty}=b0.into();",
        ]
        previous = "base"
        for i, term in enumerate(self.terms, 1):
            op = "add" if term[0] == "+" else "sub"
            lines.append(
                f"    let v{i}={previous}.checked_{op}({term[1:]}).expect('{self.tag(i)}');"
            )
            previous = f"v{i}"
        return "\n".join(lines + [f"    {previous}", "}", ""])

    def oracle(self, row):
        out, index = super().oracle(row)
        if index:
            out = (self.tag(index), (), ())
        return out, index


def more():
    modules = {}
    for cases in groups().values():
        first = cases[0]
        args = first.signed, first.width
        pair = ("+a", "+b", "-a", "+b", "+a")
        extra = [Routed(label, *args, pair) for label in ("shared", "different")]
        extra.extend(
            [
                Case("cash", *args, ("+a", "+1", "-a", "+255")),
                Case("caploss", *args, ("+a", "+1", "-a", "+254")),
                Case("swapfee", *args, ("+b", "+a", "-b", "+42", "-a", "+b", "+a")),
                Case("opposite", *args, ("-a", "-b", "+a", "-42", "+b", "-a", "-a")),
            ]
        )
        if first.width in (16, 128):
            cycle = ("+a", "+b", "-a", "-b")
            extra.extend(
                [
                    Case("cross31", *args, cycle * 7 + ("+a", "+b", "+a")),
                    Case("cross32", *args, cycle * 7 + ("+a", "+b", "+a", "+b")),
                    Case("cross33", *args, cycle * 8 + ("+510",)),
                ]
            )
        modules["clearing_" + first.ty] = extra
    return modules
