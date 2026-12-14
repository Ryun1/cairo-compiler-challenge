"""Translate captures to untrusted Lean certificate candidates."""

import re
import sys

from inputs import HERE, render

sys.path.insert(1, str(HERE.parent / "chunkcheck"))
from machine import Image, require

RETURN = (
    "Enum<ut@core::panics::PanicResult::<(core::integer::u128,)>, "
    "Struct<ut@Tuple, u128>, "
    "Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
)


def abi(text, n):
    table = {}
    for line in text.splitlines():
        if line.startswith("type "):
            key, typ = re.fullmatch(
                r"type \[(\d+)\] = (.+?) \[storable: .*\];", line
            ).groups()
            require(key not in table, "duplicate type")
            table[key] = typ

    def expand(key):
        return re.sub(r"\[(\d+)\]", lambda m: expand(m[1]), table[key])

    [(lhs, rc, result)] = re.findall(
        r"^\[\d+\]@F0\((.*?)\) -> \(\[(\d+)\], \[(\d+)\]\);$", text, re.MULTILINE
    )
    slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
    require(
        lhs == ", ".join(f"[{i}]: [{t}]" for i, (_, t) in enumerate(slots)),
        "argument order",
    )
    require(
        [expand(t) for _, t in slots] == ["RangeCheck", *(["u128"] * n)],
        "argument types",
    )
    require(slots[0][1] == rc and expand(result) == RETURN, "result shape")


def arg(n, fp, offset):
    if fp:
        return f"(.arg {offset + n + 2})"
    return f"(.prev {-1 - offset})"


def operations(image, n, start=0):
    stop = min(pc for pc in image.hints if pc >= start)
    ops = []
    for pc, i in image.code.items():
        if pc < start:
            continue
        if pc == stop:
            break
        if i.flags in (18500, 18502):
            a = arg(n, i.flags & 2, i.lhs)
            ops.append(f".mul {a} {i.imm}")
        elif i.dst == 0:
            a = arg(n, i.flags & 2, i.lhs)
            b = arg(n, i.flags & 8, i.rhs)
            ops.append(f".credit {a} {b}")
        else:
            a = arg(n, i.flags & 1, i.dst)
            b = arg(n, i.flags & 8, i.rhs)
            ops.append(f".debit {a} {b}")
    return render(ops)


def hint(pc, record):
    def slot(a):
        require(a[:2] == ("cell", "AP"), "non-AP reference")
        return f"({a[2]})"

    if record[0] == "AllocSegment":
        return f".allocate {pc} {slot(record[1])}"
    kind, x, k, *out = record
    require(x[0] == "read" and k[0] == "imm", "hint operands")
    name = {"DivMod": "limbs", "TestLessThan": "less"}[kind]
    return f".{name} {pc} {slot(x[1])} {k[1]} " + " ".join(map(slot, out))


def block(case, row):
    image = Image(row)
    n = len(case.weights)
    abi(row["sierra"], n)
    ops = operations(image, n, 9 if case.name == "fork" else 0)
    hints = render(hint(pc, r) for pc, r in image.hints.items())
    if case.name == "fork":
        source = case.lean.removeprefix(".credit ")
        return f"""
def source : Ledger.Sum := {source}
def actual : Image := ⟨{n},{render(image.words)},{hints}⟩
def ops : List Op := {ops}
theorem entire : Joined actual source :=
  certifyLead _ _ ops (by decide +kernel) (by
    intro xs
    simp only [source,opening,Ledger.Sum.total]
    omega)
#print axioms entire
"""
    post = str(case.post).lower()
    return f"""
def source : Source := {case.lean}
def actual : Image := ⟨{n},{render(image.words)},{hints}⟩
def ops : List Op := {ops}
theorem entire : Certified actual source {post} :=
  certify _ _ _ ops (by decide +kernel)
#print axioms entire
"""


PRE = """import Faults

open Ledger
set_option maxRecDepth 8192
set_option maxHeartbeats 8000000
"""


def control(name, row):
    from machine import hints

    abi(row["sierra"], 3)
    all_hints = render(hint(pc, r) for pc, r in hints(row["hints"]).items())
    return f"""
def actual : Image := ⟨3,{render(row["words"])},{all_hints}⟩
theorem entire : Control.Certified actual .{name} :=
  Control.certify _ _ (by decide +kernel)
#print axioms entire
"""
