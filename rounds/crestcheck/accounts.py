"""Source-level independent mixed arithmetic cases, before looking at emitted schedules."""

from dataclasses import dataclass
from itertools import product
from random import Random


@dataclass(frozen=True)
class Case:
    name: str
    signed: bool
    width: int
    terms: tuple

    @property
    def ty(self):
        return ("i" if self.signed else "u") + str(self.width)

    @property
    def lo(self):
        return -(1 << (self.width - 1)) if self.signed else 0

    @property
    def hi(self):
        return self.lo + (1 << self.width) - 1

    @property
    def key(self):
        return self.name + "_" + self.ty

    @property
    def slots(self):
        return sorted({s.lstrip("+-") for s in self.terms if s[-1].isalpha()})

    def source(self):
        ty = self.ty
        args = ", ".join(["base:" + ty] + [k + "0:u8" for k in self.slots])
        bindings = [f"let {k}:{ty}={k}0.into();" for k in self.slots]
        output = ty
        prefix = "base" + self.terms[0]
        expr = "base" + "".join(self.terms)
        rest = "".join(self.terms[1:])
        if self.name in ("live", "partial"):
            output = f"({ty},{ty})"
            bindings.append(f"let booked={prefix};")
            expr = f"(booked, booked{rest})"
        if self.name == "log":
            bindings.extend([f"let booked={prefix};", "let log=array![booked];"])
            expr = f"(*log.at(0)){rest}"
        if self.name in ("labels", "same"):
            for j, (value, label) in enumerate(
                zip(self.terms, ("first", "middle", "last"), strict=True)
            ):
                if self.name == "same" and j == 2:
                    label = "first"
                op = "add" if value[0] == "+" else "sub"
                x = f"v{j}" if j else "base"
                bindings.append(
                    f"let v{j + 1}={x}.checked_{op}({value[1:]}).expect('{label}');"
                )
            expr = "v3"
        body = "\n    ".join(bindings + [expr])
        return f"pub fn {self.key}({args})->{output}{{\n    {body}\n}}\n"

    def amounts(self, args):
        values = dict(zip(self.slots, args, strict=True))
        for token in self.terms:
            raw = token[1:]
            x = values[raw] if raw in values else int(raw)
            yield x if token[0] == "+" else -x

    def inputs(self):
        lo, hi = self.lo, self.hi
        for args in product((0, 1, 127, 254, 255), repeat=len(self.slots)):
            starts = {lo, lo + 1, 0, hi - 1, hi}
            total = 0
            for amount in self.amounts(args):
                total += amount
                for edge in (lo - 1, lo, lo + 1, hi - 1, hi, hi + 1):
                    if lo <= edge - total <= hi:
                        starts.add(edge - total)
            for start in sorted(starts):
                yield start, *args
        rng = Random(self.key)
        for _ in range(32):
            yield rng.randint(lo, hi), *(rng.randrange(256) for _ in self.slots)

    def oracle(self, row):
        current = row[0]
        if not self.lo <= current <= self.hi or any(not 0 <= x <= 255 for x in row[1:]):
            raise ValueError("ill-typed amount")
        log = ()
        for i, amount in enumerate(self.amounts(row[1:]), start=1):
            current += amount
            if not self.lo <= current <= self.hi:
                op = "add" if self.terms[i - 1][0] == "+" else "sub"
                failure = (
                    "Underflow" if self.signed and current < self.lo else "Overflow"
                )
                label = f"{self.ty}_{op} {failure}"
                if self.name in ("labels", "same"):
                    label = (
                        "first",
                        "middle",
                        "last" if self.name == "labels" else "first",
                    )[i - 1]
                return (label, (), log), i
            if i == 1:
                first = current
                if self.name == "log":
                    log = ((first,),)
        result = (first, current) if self.name in ("live", "partial") else (current,)
        return (None, result, log), None


def suite():
    for w in (16, 32, 64, 128):
        for signed in (True, False):
            boundary = (1 << min(127, w - int(signed))) - 1
            terms = {
                "credit": ("+255", "-a", "+255"),
                "debit": ("-255", "+a", "-255"),
                "lower": ("+254", "-a", "+256"),
                "upper": ("+256", "-a", "+254"),
                "mirror": ("-254", "+a", "-256"),
                "return": ("-256", "+a", "-254"),
                "split": ("+254", "-a", "+256", "-b", "+256"),
                "dual": ("+257", "-a", "+257", "-258", "+b", "-257"),
                "circle": ("+256", "-a", "+256", "-256", "+b", "-256"),
                "repeat": ("-512", "+a", "-255", "+a", "-255", "+a", "-255"),
                "moving": ("+a", "+256", "-b", "+256", "+a"),
                "fits": ("+" + str(boundary - 512), "-a", "+512"),
                "excess": ("+" + str(boundary - 511), "-a", "+512"),
                "live": ("+255", "-a", "+255"),
                "partial": ("+255", "-255", "+a", "-255"),
                "log": ("+255", "-a", "+255"),
                "labels": ("+255", "-a", "+255"),
                "same": ("+255", "-a", "+255"),
            }
            if w in (16, 128):
                for length in (31, 32, 33, 65):
                    terms[f"window{length}"] = (("+255", "-a") * 33)[:length]
            for name, steps in terms.items():
                yield Case(name, signed, w, steps)


def groups():
    modules = {}
    for case in suite():
        modules.setdefault("billing_" + case.ty, []).append(case)
    return modules


def sources():
    return {
        key: "use core::num::traits::{CheckedAdd,CheckedSub};\n"
        + "\n".join(c.source() for c in cases)
        for key, cases in groups().items()
    }
