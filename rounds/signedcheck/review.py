"""Validate declared ABI, bounded result types and emitted code independently."""

import argparse
import json
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from evaluate import Invalid, Program, Signed, W, compare, model, require
from examples import examples
from record import HERE, NEW, PRIOR, TEMP, capture, inputs, report, sources

RECEIPT = HERE / "programs.json"


def abi(text, p):
    table = {}
    for line in text.splitlines():
        if line.startswith("type "):
            key, ty = re.fullmatch(
                r"type \[(\d+)\] = (.+?) \[storable: .*\];", line
            ).groups()
            require(key not in table, "type redefinition")
            table[key] = ty

    def expand(ty):
        return re.sub(r"\[(\d+)\]", lambda m: expand(table[m[1]]), ty)

    ex = p.ex
    [(lhs, rhs)] = re.findall(
        r"^\[\d+\]@F0\((.*?)\) -> \((.*?)\);$", text, re.MULTILINE
    )
    slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
    require(
        lhs == ", ".join(f"[{i}]: [{t}]" for i, (_, t) in enumerate(slots)),
        "slot order",
    )
    builtin = ["RangeCheck"] if p.has_rc else []
    require(
        [expand(table[t]) for _, t in slots] == builtin + list(ex.inputs), "input types"
    )
    typ = f"core::integer::{ex.out}"
    field = ex.out
    if ex.pair:
        typ = f"({typ}, {typ})"
        field = f"Struct<ut@Tuple, {field}, {field}>"
    result = (
        f"Enum<ut@core::panics::PanicResult::<({typ},)>, "
        f"Struct<ut@Tuple, {field}>, Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
    )
    require(expand(rhs) == ", ".join(builtin + [result]), "output type")

    functions = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    calls = re.findall(r"^\[(\d+)\]\(", text, re.MULTILINE)
    actual = [
        expand(functions[k])
        for k in calls
        if functions[k].startswith("bounded_int_") or "_overflowing_" in functions[k]
    ]
    expected = []
    ranges = set()
    env = {f"x{i}": ty for i, ty in enumerate(ex.inputs)}
    for i, ((a, op, b), (lo, hi)) in enumerate(
        zip(ex.operations, ex.intervals(), strict=True)
    ):
        name = "sub" if op == "-" else "add"
        if p.elided[i]:
            if isinstance(a, int) and op == "+":
                a, b = b, a

            def arg(v):
                if isinstance(v, str):
                    return env[v]
                ranges.add((v, v))
                return f"BoundedInt<{v}, {v}>"

            expected.append(f"bounded_int_{name}<{arg(a)}, {arg(b)}>")
            env[f"y{i}"] = f"BoundedInt<{lo}, {hi}>"
            ranges.add((lo, hi))
        else:
            expected.append(f"{ex.out}_overflowing_{name}_impl")
            env[f"y{i}"] = ex.out
    require(actual == expected, "signed operation order or operand types")
    require(
        {v for v in table.values() if v.startswith("BoundedInt")}
        == {f"BoundedInt<{lo}, {hi}>" for lo, hi in ranges},
        "range mismatch",
    )


def template(ex):
    if len(ex.operations) == 3:
        return "reuse" if ex.pair else "total"
    if len(ex.operations) == 2:
        return f"escapes {ex.width} {str(ex.pair).lower()}"
    [(lhs, op, rhs)] = ex.operations
    sub = str(op == "-").lower()
    left = isinstance(lhs, int)
    if len(ex.inputs) == 1:
        return f"scalar {sub} {str(left).lower()} ({lhs if left else rhs})"
    return f"binary {sub}"


def prove(programs):
    code = [(HERE / f).read_text() for f in ("Encoding.lean", "Templates.lean")] + [
        "open Checked.Signed"
    ]
    names = set()
    for name, ex in examples().items():
        if not any(ex.erasable()):
            continue
        words = programs[name]["words"]
        names.add("image_" + name)
        code.append(
            f"theorem image_{name} : {template(ex)} = {words} := by decide +kernel"
        )
        code.append(f"#print axioms image_{name}")
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text("\n".join(code))
        result = subprocess.run(
            ["lean", "-M2000", "-j2", "-DwarningAsError=true", path],
            text=True,
            capture_output=True,
            check=False,
            timeout=120,
        )
        require(result.returncode == 0, result.stdout[-1400:] + result.stderr[-500:])
        printed = set()
        for line in result.stdout.splitlines():
            if m := re.fullmatch(r"'(.*)' does not depend on any axioms", line):
                printed.add(m[1])
                continue
            m = re.fullmatch(r"'(.*)' depends on axioms: \[(.*)\]", line)
            require(
                m
                and set(m[2].split(", "))
                <= {"propext", "Classical.choice", "Quot.sound"},
                "unexpected axiom",
            )
            printed.add(m[1])
        require(
            names
            | {
                "Checked.Signed." + n
                for n in ["forward", "backward", "injective", "paths", "flags"]
            }
            == printed,
            "missing proof",
        )


def reject(action, reasons):
    try:
        action()
    except Invalid as err:
        require(str(err) in reasons, "unrelated rejection")
        return
    raise ValueError("mutation survived")


def mutate(p, raw):
    def edit(offset, delta):
        words = p.words.copy()
        words[offset] += delta
        return Program(dict(raw, words=words), p.ex, True)

    values = tuple(range(1, len(p.ex.inputs) + 1))
    expected, _ = model(p, values)
    # Change a constant by one or replace the second operand with
    # the first input. All of these edits leave a decodable program.
    if len(values) == 1:
        literal = next(
            i
            for i, val in enumerate(p.words)
            if 1 < abs(val) < 1 << 128
            and (i - 1) in p.code
            and p.code[i - 1].imm is not None
        )
        altered = edit(literal, 1)
    else:
        pc = next(j for j, i in p.code.items() if i.flags in (18473, 18474))
        altered = edit(pc, -(1 << 32))
    require(Signed(altered, values).run() != expected, "operand change")
    text = re.sub(
        r"= BoundedInt<(-?\d+),",
        lambda m: f"= BoundedInt<{int(m[1]) - 1},",
        raw["sierra"],
        count=1,
    )
    reject(
        lambda: abi(text, p),
        {"range mismatch", "signed operation order or operand types"},
    )
    if not p.has_rc:
        return 2
    text = raw["hints"].replace("offset: -1", "offset: -2", 1)
    reject(
        lambda: Program(dict(raw, hints=text), p.ex, True), {"hint schema or operand"}
    )
    # Deliberately admit each wrong exit at an exact signed boundary
    # through a one-unit weakening. Check both the pristine constraint
    # and that the mutation changes an externally observable result.
    h = 1 << (p.ex.width - 1)
    high = (1 if p.ex.pair else -1, 0, h - 1)
    low = (0, 0, -h)
    max_ok = (0, 0, h - 1)
    for x, forced, pos, old in [
        (high, (True,), 17 if 2 * h == W else 20, W - h),
        (low, (False, False), 7, W + h),
        (max_ok, (False, True), 12, h),
    ]:
        require(p.words[pos] == old, "wrong bound slot")
        reject(
            lambda x=x, forced=forced: Signed(p, x, force=forced).run(), {"failed RC"}
        )
        fake = Signed(edit(pos, -1), x, force=forced).run()
        require(fake[:2] != model(p, x)[0][:2], "missing signed counterexample")
    for x in [high, (-high[0], 0, -h)]:
        data = model(p, x)[0][0]
        require(data is not None, "unreachable panic")
        require(
            Signed(edit(p.words.index(data), 1), x).run()[0] == data + 1,
            "changed panic",
        )
    return 8


def review(data):
    require(data["inputs"] == inputs() and data["sources"] == sources(), "source drift")
    require(
        [data["revisions"][a]["commit"] for a in "AB"] == [PRIOR, NEW], "revision drift"
    )
    programs = data["programs"]
    require(
        programs["A"].keys() == programs["B"].keys() == examples().keys(), "coverage"
    )
    require(
        data["samples"] == [report(a, programs[a]) for a in "ABBA"], "receipt drift"
    )
    prove(programs["B"])
    stats = Counter()
    for name, ex in examples().items():
        before, after = (programs[arm][name] for arm in "AB")
        a, b = Program(before, ex, False), Program(after, ex, True)
        abi(before["sierra"], a)
        abi(after["sierra"], b)
        counts = compare(a, b)
        if not any(b.elided):
            require(before == after, "control changed")
            stats["controls"] += 1
            stats["control_pairs"] += counts["pairs"]
            stats["control_panics"] += counts["panic"]
        else:
            stats.update(counts)
            stats["changed"] += 1
            stats["no_rc"] += not b.has_rc
            stats["removed"] += sum(b.elided)
            stats["mutations"] += mutate(b, after)
            stats["words_before"] += len(a.words)
            stats["words_after"] += len(b.words)
    return dict(sorted(stats.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    TEMP.mkdir(parents=True, exist_ok=True)
    data = json.loads(RECEIPT.read_text())
    print(review(data), flush=True)
    if args.rebuild:
        fresh = capture()
        for key in ("samples", "programs", "sources", "inputs"):
            require(data[key] == fresh[key], "changed " + key)


if __name__ == "__main__":
    main()
