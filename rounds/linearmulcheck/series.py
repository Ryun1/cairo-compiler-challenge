"""Match source computations and the exact checked operations in both programs."""

import re
from dataclasses import dataclass

from products_cases import EXPRS

# isort: split
from plan import BOOL, Flow
from routing import PANIC, branch_code, declarations, require, result, wide_hints

BASIS = ("xy", "xu", "xv", "yu", "yv", "uu", "uv")
CANCEL = {"same", "swapped", "outer", "repeat", "reversed", "prefix", "logged"}


@dataclass(frozen=True)
class Term:
    coefs: tuple
    display: str

    def __add__(self, other):
        return Term(
            tuple(a + b for a, b in zip(self.coefs, other.coefs, strict=True)),
            f"({self.display}+{other.display})",
        )

    def __sub__(self, other):
        return Term(
            tuple(a - b for a, b in zip(self.coefs, other.coefs, strict=True)),
            f"({self.display}-{other.display})",
        )

    def lean(self, k=0):
        return "⟨" + ",".join(map(str, (*self.coefs, k))) + "⟩"

    def evaluate(self, values):
        x, y, u, v = values[:4]
        return sum(
            c * z
            for c, z in zip(
                self.coefs,
                (x * y, x * u, x * v, y * u, y * v, u * u, u * v),
                strict=True,
            )
        )


def atom(a, b):
    key = "".join(sorted([a, b], key="xyuv".index))
    require(key in BASIS, "unknown factor")
    return Term(tuple(int(k == key) for k in BASIS), f"({a}*{b})")


def formulas(kind, flag):
    xy, xu, xv, _yu, yv, uu, uv = [atom(*k) for k in BASIS]
    vu, yx, uy = atom("v", "u"), atom("y", "x"), atom("u", "y")
    ans = {
        "same": xy - uv + uv,
        "swapped": xy - uv + vu,
        "outer": vu + (yx - uv),
        "repeat": xy - uu + uu,
        "reversed": uv - (uv - xy),
        "wrong": xy - uv + uy,
        "prefix": xy + uv - uv,
        "sibling": xy - uv + xy,
        "difference": xy - uv - yx,
        "branch": ((xy - uv) if flag else xv) + vu,
        "logged": xy - uv + vu,
        "wide": xy - uv + vu,
    }[kind]
    out = xy - uv if kind in ("logged", "wide") else xu + yv
    return xy, uv, ans, out


class Product:
    pair = True
    n = 2

    def __init__(self, key, raw, candidate):
        self.key = key
        self.raw = raw
        kind, width = key.split("_")
        require(kind in EXPRS, "unknown product")
        self.kind = kind
        self.w = int(width)
        self.s = self.w if kind == "wide" else self.w // 2
        self.changed = candidate and kind in CANCEL
        self.flags = int(kind == "branch")
        self.has_rc = not (self.changed and kind == "logged")
        self.ex = self
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.log_site = len(self.words)
        self.payload = len(self.words) - 7
        require(self.hints.keys() <= self.code.keys(), "hint boundary")
        self.validate()

    def checks(self, flag):
        if self.kind == "wide":
            raise ValueError("wide has checked products")
        xy, uv, ans, out = formulas(self.kind, flag)
        checks = []
        if self.kind == "prefix":
            checks.append(("+", xy + uv))
        if not self.changed:
            op = "-" if self.kind in ("reversed", "difference", "prefix") else "+"
            checks.append((op, ans))
        if self.kind != "logged":
            checks.append(("+", out))
        return checks

    def validate(self):
        entries = self.raw["entries"]
        fs = list(declarations(self.raw["sierra"], entries))
        prefix = ["RangeCheck"] if self.has_rc else []
        params = prefix + [f"i{self.s}"] * 4 + [BOOL] * self.flags
        ret = ", ".join(prefix + [result(self.w, 2)])
        require(fs[0][:2] == (params, ret), "entry signature")
        by_id = {uid: pc for uid, _, pc in entries}
        require(
            len(by_id) == len(entries)
            and entries[0][2] == 0
            and entries[-1][2] == self.payload,
            "boundary map",
        )
        for i, ((_, _, start), end, (args, out, ops)) in enumerate(
            zip(
                entries,
                [e[2] for e in entries[1:]] + [len(self.words)],
                fs,
                strict=True,
            )
        ):
            require(start in self.code and start < end, "boundary")
            calls = []
            for pc, ins in self.code.items():
                if not start <= pc < end:
                    continue
                if ins.flags == 4356:
                    calls.append(pc + ins.imm)
                elif ins.flags in (519, 518, 263, 2566):
                    require(
                        start <= pc + ins.imm < end and pc + ins.imm in self.code,
                        "invalid branch",
                    )
            names = [
                by_id[int(m[1])]
                for op in ops
                if (m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op))
            ]
            require(names == calls, "dispatch")
            if i:
                if self.kind == "wide" and self.w == 128 and i == 1:
                    require(
                        args == ["RangeCheck", "i128", "i128"]
                        and out == "RangeCheck, " + result(128, 1),
                        "magnitude helper",
                    )
                else:
                    require(
                        out == PANIC
                        and args == (["felt252"] if start == self.payload else []),
                        "panic helper",
                    )
        checked = [op for op in fs[0][2] if "overflowing_" in op]
        if self.kind == "wide":
            expected = ["-", "+"] if self.w == 128 else ["-"]
        else:
            expected = [op for op, _ in self.checks(0)]
        require(
            checked
            == [
                f"i{self.w}_overflowing_{'add' if op == '+' else 'sub'}_impl"
                for op in expected
            ],
            "checked operations",
        )
        self.keep = len(expected)
        if self.kind == "wide":
            return
        self.check_hints()

    def check_hints(self):
        # Reuse the exact two-hint guard schema, with allocation controlled
        # by the logging case independently of the boolean selector.
        from types import SimpleNamespace

        schema = SimpleNamespace(
            code=self.code,
            keep=self.keep,
            flags=self.kind == "logged",
            payload=self.payload,
            hints=self.hints,
            w=self.w,
            log_site=len(self.words),
        )
        Flow.check_hints(schema)
        self.log_site = schema.log_site
