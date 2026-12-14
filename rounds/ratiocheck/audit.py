"""Recompute the closed wrappers, their word certificates and negative examples."""

import argparse
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from check_ratios import CASES, MODULE, SUITE, image, method
from ratios import HERE, K, R
from windows import Cast, extract, test

# isort: split
from layouts import Layout, Module
from machine import Invalid, P, require

LIBRARY = (
    "proof/Arithmetic.lean",
    "proof/Product.lean",
    "radix/Guarantee.lean",
    "radix/Verifier.lean",
    "validation/Translation.lean",
    "division/Division.lean",
)


def check_types(data):
    for arm in "AB":
        module = Module(image(data, arm, MODULE))
        integer = Layout("u128")
        for name, case in CASES.items():
            f = module.function(f"{MODULE}::{MODULE}::{name}")
            args = [integer]
            if case.constant is None:
                args.append(Layout(f"u{case.bits}"))
            if case.reverse:
                args.reverse()
            result = integer if case.mode == "branch" else Layout("option", (integer,))
            require(
                f.inputs == tuple(args) and f.result == result,
                "incorrect type or argument order",
            )
            require(not f.metered and f.tagged, "unexpected panic ABI")
            if case.stages:
                require(
                    case.rate_max < K and 1 < case.divisor < 1 << 58,
                    "unsafe stage limits",
                )
                if case.stages == 1:
                    require(case.rate_max <= case.divisor, "unsafe single stage")


def before_after(data):
    # Untargeted methods still call earlier helpers. Normalize only the
    # address of each call, which must resolve to the same function ordinal.
    for name, c in CASES.items():
        if c.stages:
            continue
        arms = []
        for arm in "AB":
            raw = image(data, arm, MODULE)
            i, j = method(raw, name)
            entries = {v[2]: n for n, v in enumerate(raw["entries"])}
            body = raw["words"][i:j]
            pos = 0
            calls = 0
            while pos < len(body):
                flags = body[pos] >> 48
                if flags == 4356:
                    dest = i + pos + body[pos + 1]
                    require(entries.get(dest) == int(c.up), "control dispatch")
                    body[pos + 1] = entries[dest]
                    calls += 1
                pos += 1 + int(bool(flags & 4))
            require(calls == 1 and pos == len(body), "unexpected control code")
            arms.append(body)
        require(arms[0] == arms[1], "untargeted method changed")


def malformed(window):
    # Distinct counterexamples if a verifier were to omit each RC.
    # These inputs are local to the window, not whole-program observations.
    d = window.divisor

    def checks(n, q, r):
        require((q * d + r) % P == n, "counterexample lost field equality")
        return r < R, (r + (R - d)) % P < R, q < R

    require(checks(0, 1, P - d) == (False, True, True), "raw r")
    require(checks(d, 0, d) == (True, False, True), "shift")
    require(checks(0, P // d, P % d) == (True, True, False), "raw q")


def masks():
    # With either cast RC deleted, an opposite-branch witness exists.
    fail = P - K
    require(fail >= R and (fail + K) % P == 0, "false overflow")
    good = R
    require(good >= R and (K + R - K) % P == good, "false success")


def negative(c, words, off, meta, helper):
    count = 0

    def reject(w, m):
        nonlocal count
        try:
            test(c, w, off, m, helper)
        except Invalid:
            count += 1
            return
        raise RuntimeError("accepted altered instructions or metadata")

    # Corrupt low and high bits, covering register references, literals,
    # immediate amounts, PC targets and flag fields in all checked bodies.
    for i in range(len(words)):
        for bit in (0, 63):
            changed = words.copy()
            changed[i] ^= 1 << bit
            reject(changed, meta)
    for pc, hint in meta.items():
        removed = meta.copy()
        del removed[pc]
        reject(words, removed)
        reject(words, removed | {off + len(words): hint})
        if hint[0] == "DivMod":
            op, n, d, q, r = hint
            for fields in (
                (op, n, d, r, q),
                (op, n, d, q, q),
                (op, n, ("imm", d[1] + 1), q, r),
                (op, ("read", q), d, q, r),
            ):
                reject(words, meta | {pc: fields})
        else:
            reject(words, meta | {pc: hint[:-1] + (("cell", "FP", 0),)})
    return count


def certify(windows, casts):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        domain = root / "Domain.lean"
        domain.write_text("\n".join((HERE.parent / p).read_text() for p in LIBRARY))

        def check(path, labels):
            process = subprocess.run(
                [
                    "lean",
                    "-j1",
                    "-DwarningAsError=true",
                    "-R",
                    path.parent,
                    "-o",
                    root / (path.stem + ".olean"),
                    path,
                ],
                text=True,
                stdout=subprocess.PIPE,
                check=False,
                env=dict(os.environ, LEAN_PATH=folder),
            )
            output = process.stdout
            if process.returncode:
                raise ValueError(output)
            require("sorry" not in output and "error:" not in output, "invalid proof")
            results = set()
            for line in output.splitlines():
                match = re.fullmatch(r"'([^']+)' depends on axioms: \[([^\]]*)\]", line)
                if match:
                    require(
                        set(match[2].split(", "))
                        <= {"propext", "Classical.choice", "Quot.sound"},
                        "unexpected axiom",
                    )
                    results.add(match[1])
                if match := re.fullmatch(
                    r"'([^']+)' does not depend on any axioms", line
                ):
                    results.add(match[1])
            require(labels <= results, "missing kernel output")

        check(HERE.parent / "regions/commission/Ratio.lean", {"Ratio.specification"})
        check(domain, set())
        check(
            HERE / "Slots.lean",
            {
                "Slots." + n
                for n in (
                    "division",
                    "increment",
                    "direct",
                    "dual",
                    "correct",
                    "complete",
                    "product",
                )
            },
        )
        check(HERE / "Kernel.lean", {"Slots.Kernel.certify"})
        check(HERE / "Narrow.lean", {"Slots.Narrow.certify"})
        proof = ["import Narrow\nopen Checked.DivMod Slots.Kernel\n"]
        labels = set()
        for i, w in enumerate(windows):
            name = f"site{i}"
            labels.add(name)
            proof.append(f"""
def s{i} : Window := {w.lean()}
theorem {name} : Certified s{i} := certify _ (by decide +kernel)
#print axioms {name}
""")
        for i, c in enumerate(casts):
            name = f"castSite{i}"
            labels.add(name)
            proof.append(f"""
theorem {name} : Slots.Narrow.Certified {c.lean()} :=
  Slots.Narrow.certify _ _ _ _ _ (by decide +kernel)
#print axioms {name}
""")
        sites = root / "Sites.lean"
        sites.write_text("".join(proof))
        check(sites, labels)
        print(
            "Certified", len(windows), "divisions and", len(casts), "narrowing windows"
        )


def audit(prove):
    data = SUITE.read()
    check_types(data)
    before_after(data)
    masks()
    windows = []
    casts = []
    stats = Counter()
    for _, c, w, i, m, h in extract(image(data, "B", MODULE)):
        found = test(c, w, i, m, h)
        for window in found:
            if isinstance(window, Cast):
                casts.append(window)
            else:
                windows.append(window)
                malformed(window)
        stats["words"] += len(w)
        stats["hints"] += len(m)
        stats["mutants"] += negative(c, w, i, m, h)
        if c:
            stats[f"methods_{c.stages}"] += 1
            stats["jumps"] += int(c.stages == 2)
    require(len(windows) == sum(c.stages for c in CASES.values()), "site count")
    require(len(casts) == stats["jumps"], "missing narrowing windows")
    print("coverage", dict(stats))
    print("distinct divisors", len({w.divisor for w in windows}))
    if prove:
        certify(windows, casts)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--lean", action="store_true")
    audit(cli.parse_args().lean)
