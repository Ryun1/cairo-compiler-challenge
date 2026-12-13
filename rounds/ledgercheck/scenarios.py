"""Mixed posted payments, invoice reconciliation, signed risk and branch fixtures."""

import re
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent

KINDS = (
    "posted",
    "difference",
    "recover",
    "locked",
    "overdraw",
    "adjust",
    "cross",
    "priced",
    "mark",
    "log",
    "observed",
    "net",
    "wrap",
)
MODES = ("never", "default", "always")
WIDTHS = (16, 32, 64, 128)
IMAGE = HERE / "bundles.json.gz"


@dataclass(frozen=True)
class Deal:
    kind: str
    incoming: bool
    seal: int

    @property
    def name(self):
        return f"{self.kind}_{'in' if self.incoming else 'out'}"

    def cairo(self, w):
        wide, tiny, qty = f"i{w}", f"i{w // 2}", f"u{w // 2}"
        params = (
            [f"b: {wide}"]
            + [f"{n}: {tiny}" for n in "acde"]
            + [f"k{i}: {qty}" for i in range(4)]
            + ["side: bool"]
        )
        first = "+" if self.incoming else "-"
        opposite = "-" if self.incoming else "+"
        stream = f"b {first} r {first} s {first} t {first} q"
        marks = "let (m, n, j) = rates::spread(x, y, u, v);"
        operations = {
            "posted": (f"let p = {stream};", f"p {opposite} r", "x + y", "p"),
            "difference": (
                "let l = b + x; let h = b + y; let p = l - h;",
                "p",
                f"h {first} r {first} t",
                "l",
            ),
            "recover": (
                "let l = b + x; let h = b - y; let p = l - h;",
                "p",
                "l - p",
                f"h {first} r {first} q",
            ),
            "locked": (
                "let l = b + x; if side { panic_with_felt252('locked'); } let h = b + y;",
                "l - h",
                f"h {first} r {first} s",
                "l",
            ),
            "overdraw": (
                f"let p = {stream} {opposite} q {opposite} t {opposite} s {opposite} r;",
                "p",
                f"p {opposite} (-1)",
                "b",
            ),
            "adjust": (
                f"let l = b {first} r; let h = if side {{ l {first} s }} else {{ l {opposite} s }};",
                "h",
                f"h {first} t {first} q",
                "l",
            ),
            "cross": (
                "let l = b + x * y; let h = b - u * v; let p = l - h;",
                "p",
                "l",
                "h",
            ),
            "priced": (
                "let l = b + x * y; let h = b + u * v; let p = l - h;",
                "p",
                f"p {first} q {first} s",
                "l",
            ),
            "mark": (f"{marks} let p = {stream};", f"p {first} m", "n", "j"),
            "log": (
                "let l = b + x; let mut history = array![]; history.append(l); let saved = *history.at(0); let h = b + y;",
                "l - h",
                f"h {first} t {first} s",
                "saved",
            ),
            "observed": (
                f"let p = {stream}; if p == 0 {{ panic_with_felt252('settled'); }}",
                f"p {first} r {first} s",
                "x - u",
                "p",
            ),
            "net": (
                f"{marks} let p = if side {{ m }} else {{ n }}; let l = b + p; let h = b + j;",
                "l - h",
                "l",
                f"h {first} s {first} t",
            ),
            "wrap": (
                f"let p = {stream}; let (z, overflow) = p.overflowing_{'add' if self.incoming else 'sub'}(-1);",
                "z",
                "if overflow { 1 } else { 0 }",
                "p",
            ),
        }
        setup, left, right, extra = operations[self.kind]
        body = (
            setup
            + "\n    "
            + f"let first = {left};\n    let second = {right};\n    let third = {extra};"
        )
        binds = [(v, a) for v, a in zip("xyuv", "acde", strict=True)] + [
            (v, f"k{i}") for i, v in enumerate("rstq")
        ]
        pre = "\n    ".join(
            f"let {v}: {wide} = {a}.into();"
            for v, a in binds
            if v in set(re.findall(r"\b[a-z]\b", body))
        )
        return f"""pub fn {self.name}({", ".join(params)}) -> ({wide}, {wide}, {wide}, {wide}) {{
    {pre}
    {body}
    (first, second, third, {self.seal})
}}
"""


def cases():
    return [
        Deal(kind, incoming, 11 + 2 * i + int(incoming))
        for i, kind in enumerate(KINDS)
        for incoming in (False, True)
    ]


def source(w, mode):
    require_mode = MODES.index(mode)
    annotation = ("#[inline(never)]", "", "#[inline(always)]")[require_mode]
    wide = f"i{w}"
    roots = "\n".join(d.cairo(w) for d in cases())
    return f"""use core::num::traits::{{OverflowingAdd, OverflowingSub}};

{roots}
mod rates {{
    {annotation}
    pub fn spread(x:{wide}, y:{wide}, u:{wide}, v:{wide}) -> ({wide},{wide},{wide}) {{
        (x*y-u*v, x*u-y*v, x*y-u*v+u*v)
    }}
}}
"""


def program_set():
    return {f"ledger_{w}_{mode}": source(w, mode) for w in WIDTHS for mode in MODES}
