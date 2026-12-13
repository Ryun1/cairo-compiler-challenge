"""Independent typed source suite and interleaved assembly capture."""

import gzip
import json
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

OLD = ("certified", "af2058f56c179ff71c60c061ea736c0134499f9f")
NEW = ("envelope", "b1225347895b106c6d332ff5c2106d363cddc665")
IMAGE = HERE / "inputs.json.gz"
WIDTHS = (16, 32, 64, 128)


@dataclass(frozen=True)
class Update:
    kind: str
    w: int
    sub: bool
    terms: tuple

    @property
    def h(self):
        return 1 << (self.w - 1)

    @property
    def r(self):
        return 1 << (self.w // 2 - 1)

    @property
    def op(self):
        return "-" if self.sub else "+"

    @property
    def slots(self):
        return [v for v in ("x", "y") if v in self.terms]

    def values(self, row):
        env = dict(zip(self.slots, row[1:], strict=True))
        return [env.get(t, t) for t in self.terms]

    def program(self):
        out = f"i{self.w}"
        small = f"i{self.w // 2}"
        result = f"({out}, {out})" if self.kind == "live" else out
        args = [f"b: {out}"] + [f"raw_{k}: {small}" for k in self.slots]
        lines = [f"let {k}: {out} = raw_{k}.into();" for k in self.slots]
        current = "b"
        for j, t in enumerate(self.terms):
            lines.append(f"let p{j} = {current} {self.op} ({t});")
            current = f"p{j}"
            if j == 0 and self.kind == "pause":
                lines.append("if p0 == 0 { panic_with_felt252('freeze'); }")
        lines.append(f"(p0, {current})" if self.kind == "live" else current)
        return (
            f"pub fn settle({', '.join(args)}) -> {result} {{\n    "
            + "\n    ".join(lines)
            + "\n}\n"
        )


def suite():
    rows = {}
    for w in WIDTHS:
        r = 1 << (w // 2 - 1)
        kinds = {
            "over": (r, "x", r),
            "under": (1 - r, "x", 1 - r),
            "bridge": (r, "x", r, r, "y", r),
            "valley": (1 - r, "x", 1 - r, 1 - r, "y", 1 - r),
            "fixed": (3, 17, 1, 8),
            "early": (r - 1, "x", r),
            "late": (r, "x", r - 1),
            "rise": (2 - r, "x", 1 - r),
            "fall": (1 - r, "x", 2 - r),
            "cancel": (r, "x", -r),
            "different": ("x", "y", "x"),
            "live": ("x",) * 3,
            "pause": ("x",) * 3,
            **{
                f"same{n}": ("x",) * n
                for n in ((2, 3, 8, 32) if w in (16, 128) else (2, 3, 8))
            },
        }
        for sub in (False, True):
            for kind, terms in kinds.items():
                key = f"{kind}_{'sub' if sub else 'add'}_{w}"
                rows[key] = Update(kind, w, sub, terms)
    return rows


def sources():
    return {key: v.program() for key, v in suite().items()}


def build():
    source = sources()
    data = collect.build(OLD, NEW, source)
    collect.verify(data, OLD, NEW, source)
    return data


if __name__ == "__main__":
    data = build()
    with IMAGE.open("xb") as f:
        f.write(
            gzip.compress(
                json.dumps(data, sort_keys=True, separators=(",", ":")).encode(),
                mtime=0,
            )
        )
