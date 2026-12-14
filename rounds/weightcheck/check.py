"""Lift a closed subset of CASM to typed expressions and emit kernel checks."""

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "batchcheck"))
from cases import SIZES, source
from run import Compilation

PAIR = Compilation(
    ("charges", "eeba8580cb17838990a788393f29deb5fb2f81d8"),
    ("weights", "fe1f47b902a1ff7b9b4000daf3b1551ba8abfd3f"),
    source("counter"),
    HERE.parent / "batchcheck/normalize/programs.json.gz",
)
ONE = 1 << 128


def need(test):
    if not test:
        raise ValueError("Unsupported certificate")


def locate(names, p, name):
    [n] = re.findall("^" + re.escape(name) + r"@F([0-9]+)\(", names, re.MULTILINE)
    return p["entries"][int(n)][2]


def decode(raw, price, panic):
    # Walk the nonempty successor. Each arithmetic destination is a fresh
    # AP cell, or the asserted sum yields the only value of that cell.
    w = raw.copy()

    def take(expected):
        need(w[: len(expected)] == expected)
        del w[: len(expected)]

    take(
        [
            0x0A0680017FFF8000,
            7,
            0x482680017FF98000,
            ONE - price,
            0x400280007FF87FFF,
            0x10780017FFF7FFF,
            len(raw) + 38,
            0x4825800180007FF9,
            price,
            0x400280007FF87FFF,
            0x48297FFB80007FFC,
            0x20680017FFF7FFF,
            4,
            0x10780017FFF7FFF,
            len(raw) - 13,
        ]
    )
    cells = ["guard", "gas", "guard"]
    before, after = [], []
    doing = before
    target = None

    def term(d):
        need(1 <= d <= len(cells))
        x = cells[-d]
        need(x.startswith(".") or x.startswith("("))
        return x

    while w[0] != 0x1104800180018000:
        op = w[0]
        if op == 0x4825800180007FFA:
            need(doing is before)
            target = panic - (len(raw) - len(w) + 4)
            take(
                [
                    op,
                    (1 << 32) - 1,
                    0x20680017FFF7FFF,
                    12,
                    0x1104800180018000,
                    target,
                    0x482680017FF88000,
                    1,
                    0x48127FF47FFF8000 - (len(before) << 32),
                    0x480680017FFF8000,
                    1,
                    0x48127FFB7FFF8000,
                    0x48127FFB7FFF8000,
                    0x208B7FFF7FFF7FFE,
                ]
            )
            doing = after
            cells.append("guard")
            continue
        flags = op >> 48
        dst, x, y = [32768 - ((op >> s) & 65535) for s in (0, 16, 32)]
        extra = []
        if op in (0x480280007FFB8000, 0x480280017FFB8000):
            label = expr = ".left" if y == 0 else ".right"
        elif flags == 0x4832 and dst == 0 and x == 3:
            label, expr = f".acc {y}", f"(.add .total {term(y)})"
        elif flags == 0x4830 and dst == 0:
            label, expr = f".plus {x} {y}", f"(.add {term(x)} {term(y)})"
        elif flags == 0x4830 and x == 0:
            label, expr = f".minus {dst} {y}", f"(.sub {term(dst)} {term(y)})"
        elif op == 0x484480017FFF8000:
            need(3 <= w[1] <= 16)
            extra = [w[1]]
            label, expr = f".times {w[1]}", f"(.scale {w[1]} {term(1)})"
        elif op in (0x482680017FF88000, 0x482680017FFA8000, 0x482680017FFB8000):
            expr, amount = {8: ("rc", 1), 6: ("index", 1), 5: ("suffix", 3)}[x]
            label = "." + expr
            extra = [amount]
        elif op == 0x480A7FFC7FFF8000:
            label, expr = ".stop", "stop"
        elif flags == 0x4812 and x == 1 and dst == 0:
            need(y == len(cells) - 1)
            label, expr = f".gas {y}", "gas"
        else:
            raise ValueError("Unrecognized instruction " + hex(op))
        take([op, *extra])
        cells.append(expr)
        doing.append(label)
    take([0x1104800180018000, 3 - len(raw), 0x208B7FFF7FFF7FFE])
    need(not w and target is not None)
    need(cells[-6:-1] == ["rc", "gas", "index", "suffix", "stop"])
    return f"⟨{price},{target},[{','.join(before)}],[{','.join(after)}]⟩", term(1)


def prove(data):
    src = (
        HERE / "Kernel.lean"
    ).read_text() + "\nnamespace Recurrence\nset_option maxHeartbeats 3000000\n"
    words = mutations = changed = 0
    for arm in "AB":
        p = data["programs"][arm]["batches"]
        names = data["names"][arm]["batches"]
        # The retained hint dump is a flat list, with no inner arrays.
        # Require complete consumption rather than skipping unknown entries.
        entries = re.findall(r"\(([0-9]+), (\[[^\[\]]*\])\)", p["hints"])
        need("[" + ", ".join(f"({i}, {v})" for i, v in entries) + "]" == p["hints"])
        panic = locate(
            names,
            p,
            "core::panic_with_const_felt252::<155785504323917466144735657540098748279>",
        )
        for n in SIZES[:-1]:
            start = locate(names, p, "batches::batches::net" + str(n) + "::{loop#0}")
            w = p["words"][start:]
            end = 13 + w[14]
            need(0 < end <= 72)
            raw = w[:end]
            price = raw[8]
            need(0 < price < 10000)
            hint = f"({start}, [Core(Core(TestLessThanOrEqual {{ lhs: Immediate(BigIntAsHex {{ value: {price} }}), rhs: Deref(CellRef {{ register: FP, offset: -7 }}), dst: CellRef {{ register: AP, offset: 0 }} }}))])"
            hits = [f"({i}, {v})" for i, v in entries if start <= int(i) < start + end]
            need(hits == [hint])
            t, e = decode(raw, price, panic - start)
            words += len(raw)
            for j in range(len(raw)):
                bad = raw.copy()
                bad[j] ^= 1
                try:
                    alt = decode(bad, price, panic - start)
                except (ValueError, IndexError):
                    mutations += 1
                else:
                    # A well-typed alternative can still encode different math.
                    # It must not reproduce the certified witness.
                    need(alt != (t, e))
                    # Check the actual result on an affine basis. No trust
                    # in the Python lifter to assert a mismatching result.
                    src += f"""
example : words {alt[0]} = {bad} ∧
    (output {alt[0]}).map (val 0 1 0) ≠ some (original 1 0 0 {n}) ∨
    words {alt[0]} = {bad} ∧
    (output {alt[0]}).map (val 0 0 1) ≠ some (original 0 1 0 {n}) ∨
    words {alt[0]} = {bad} ∧
    (output {alt[0]}).map (val 1 0 0) ≠ some (original 0 0 1 {n}) := by
  decide +kernel
"""
                    changed += 1
            ident = arm + str(n)
            src += f"""
def trace{ident} : Trace := {t}
theorem encoded{ident} : words trace{ident} = {raw} ∧ output trace{ident} = some {e} := by
  decide +kernel
theorem exact{ident} (t a b : Int) :
    (output trace{ident}).map (field t a b) = some (original a b t {n} % P) := by
  rw [encoded{ident}.2,Option.map_some,congruent]
  congr 2 <;>
    simp [val,original,← Int.sub_eq_add_neg]
  <;> omega
#print axioms exact{ident}
"""
    src += "end Recurrence\n"
    print(
        "paths",
        2 * (len(SIZES) - 1),
        "words",
        words,
        "invalid edits",
        mutations,
        "different witness",
        changed,
        flush=True,
    )
    need((words, mutations, changed) == (650, 635, 15))
    output = subprocess.run(
        ["lean", "-DwarningAsError=true", "--stdin"],
        text=True,
        input=src,
        stdout=subprocess.PIPE,
        timeout=300,
    )
    print(output.stdout)
    output.check_returncode()
    need("sorryAx" not in output.stdout)
    need(output.stdout.count("'Recurrence.exact") == 2 * (len(SIZES) - 1))


if __name__ == "__main__":
    prove(PAIR.read())
