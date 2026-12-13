"""Review word-level grouping, every debit prefix and failed-hint constraints."""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

# record loads the debit fixture library used in the original comparison.
import record
from cases import examples, split

sys.path.insert(1, str(record.HERE.parent / "differencecheck"))
from debit_cases import inputs as vectors
from evaluate import MESSAGE, Debit, Image, Invalid, P, W, model, require

RECEIPT = record.HERE / "programs.json"


def groups(ex):
    # Prefix selection can be followed by an existing local pass that
    # coalesces adjacent narrow debits. Keep both sides of u128 separate.
    result = []
    for i in ex.charges:
        if result and ex.widths[i] < 128 and ex.widths[result[-1][-1]] < 128:
            result[-1].append(i)
        else:
            result.append([i])
    return result


def declaration(text, ex, changed):
    table = dict(
        re.findall(r"^type \[(\d+)\] = (.+?) \[storable: .*\];$", text, re.MULTILINE)
    )

    def expand(v):
        return re.sub(r"\[(\d+)\]", lambda m: expand(table[m[1]]), v)

    [(lhs, rhs)] = re.findall(
        r"^\[\d+\]@F0\((.*?)\) -> \((.*?)\);$", text, re.MULTILINE
    )
    slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
    require(
        lhs == ", ".join(f"[{i}]: [{t}]" for i, (_, t) in enumerate(slots)),
        "parameter order",
    )
    require(
        [expand(table[t]) for _, t in slots]
        == ["RangeCheck", *(f"u{w}" for w in ex.widths)],
        "ABI inputs",
    )
    result = (
        "RangeCheck, Enum<ut@core::panics::PanicResult::<(core::integer::u256,)>, "
        "Struct<ut@Tuple, Struct<ut@core::integer::u256, u128, u128>>, "
        "Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
    )
    require(expand(rhs) == result, "ABI outputs")
    if not changed:
        return
    funcs = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    calls = [
        expand(funcs[k])
        for k in re.findall(r"^\[(\d+)\]\(", text, re.MULTILINE)
        if funcs[k].startswith(("u128_overflowing_sub", "bounded_int_add"))
    ]
    expected = []
    ranges = set()
    for i, *rest in groups(ex):
        left = f"u{ex.widths[i]}"
        top = 2 ** ex.widths[i] - 1
        for j in rest:
            expected.append(f"bounded_int_add<{left}, u{ex.widths[j]}>")
            top += 2 ** ex.widths[j] - 1
            left = f"BoundedInt<0, {top}>"
            ranges.add(left)
        require(top < W, "subtotal overflow")
        expected.append("u128_overflowing_sub")
    require(expected == calls, "unexpected grouping")
    require(
        {v for v in table.values() if v.startswith("BoundedInt")} == ranges, "bounds"
    )


def proof(group):
    code = [
        (record.HERE.parent / p).read_text()
        for p in (
            "sumproof/Casts.lean",
            "differencecheck/Encoding.lean",
            "shortcheck/Borrow.lean",
        )
    ]
    code.append("open Checked.Borrow")
    names = set()
    for name, ex in examples().items():
        if ex.control:
            continue
        key = "image_" + name
        names.add(key)
        parts = groups(ex)
        require(
            [i for chunk in parts for i in chunk] == list(ex.charges), "reordered debit"
        )
        code.append(
            f"theorem {key} : image {len(ex.widths)} {parts} = {group[name]['words']} := by decide +kernel"
        )
        code.append(f"#print axioms {key}")
    with TemporaryDirectory(dir=record.TEMP) as tmp:
        p = Path(tmp) / "Images.lean"
        p.write_text("\n".join(code))
        check = subprocess.run(
            ["lean", "-M2400", "-j2", "-DwarningAsError=true", p],
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        require(check.returncode == 0, check.stdout[-1600:] + check.stderr[-500:])
        printed = set()
        for line in check.stdout.splitlines():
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
                "Checked.Borrow." + key
                for key in ["borrow", "exact", "combined", "grouped", "total"]
            }
            <= printed,
            "missing theorem",
        )


def hints(p, parts):
    pc = 0
    expected = {}
    for part in parts:
        pc += len(part)
        expected[pc] = (
            "TestLessThan",
            ("read", ("cell", "AP", 0)),
            ("imm", W),
            ("cell", "AP", -1),
        )
        pc += 8
    expected[len(p.words) - 7] = ("AllocSegment", ("cell", "AP", 0))
    require(expected == p.hints, "hint schema")


def reject(run, why):
    try:
        run()
    except Invalid as err:
        require(str(err) == why, "unrelated rejection")
        return
    raise ValueError("edit survived")


def mutate(ex, raw):
    n = len(ex.charges)
    p = Image(raw)
    parts = groups(ex)
    hints(p, parts)
    zero = [0] * len(ex.widths)

    def edit(i, delta):
        words = p.words.copy()
        words[i] += delta
        return Image(dict(raw, words=words))

    for j, pc in enumerate(sorted(p.hints)[:-1]):
        # The success witness for a zero subtotal is zero. A fake
        # borrow should fail because the RC candidate would be W.
        fault = (j, "flip")
        require(p.words[pc + 3] == W, "borrow constant")
        reject(lambda fault=fault: Debit(p, zero, n, fault=fault).run(), "failed RC")
        require(
            Debit(edit(pc + 3, -1), zero, n, fault=fault).run()
            == (None, (0,) * j + (W - 1,)),
            "boundary mutation",
        )
    high = next(pc for pc, op in p.code.items() if op.flags == 8331) - 1
    require(p.words[high] == 0, "success high limb")
    reject(lambda: Debit(edit(high, 1), zero, n).run(), "wrong u256 encoding")
    bad = [0] + [1] * (len(zero) - 1)
    reject(
        lambda: Debit(edit(p.words.index(MESSAGE), 1), bad, n).run(), "panic payload"
    )
    text = raw["hints"].replace("offset: -1", "offset: -2", 1)
    reject(lambda: hints(Image(dict(raw, hints=text)), parts), "hint schema")
    return len(parts) + 3


def observed(ex, params):
    result, _ = model(ex, params, False)
    current = params[0]
    cells = []
    for chunk in groups(ex):
        charge = sum(params[j] for j in chunk)
        require(charge < W, "unsafe subtotal")
        current -= charge
        cells.append(current % W)
        if current < 0:
            break
    require(result == (current if current >= 0 else None), "subtotal changes outcome")
    return result, tuple(cells)


def compare(a, b, ex):
    stats = Counter()
    n = len(ex.charges)
    rows = set(vectors(ex))
    # One unit per charge exercises each exact transition from zero
    # to first failure, including all 256 uses of the same operand.
    rows.update((balance, *([1] * (len(ex.widths) - 1))) for balance in range(n + 1))
    failures = set()
    seen = set()
    for i, x in enumerate(sorted(rows)):
        expected = model(ex, x, split(ex))
        final = expected if ex.control else observed(ex, x)
        old, new = Debit(a, x, n), Debit(b, x, n)
        require(old.run() == expected and new.run() == final, "return, panic or RC")
        require(expected[0] == final[0], "different return")
        if final[0] is None:
            failures.add(len(model(ex, x, False)[1]))
        stats["ok" if final[0] is not None else "panic"] += 1
        stats["pairs"] += 1
        stats["rc_before"] += len(old.checks)
        stats["rc_after"] += len(new.checks)
        stats["steps_before"] += old.steps
        stats["steps_after"] += new.steps
        seen.update(new.visited)
        if ex.control or i % 5:
            continue
        require(Debit(b, x, n, truth=P - 1).run() == final, "nonbinary flag")
        stats["nonbinary"] += 1
        for j, (_, op) in enumerate(new.witnesses):
            if op == "AllocSegment":
                continue
            reject(
                lambda x=x, j=j: Debit(b, x, n, fault=(j, "flip")).run(), "failed RC"
            )
            stats["bad_hints"] += 1
    if not ex.control:
        require(failures == set(range(1, n + 1)), "missed failure")
        require(seen == set(b.code), "unvisited instruction")
        stats["prefixes"] += len(failures)
        stats["visited"] += len(seen)
    return stats


def review(data):
    require(
        data["inputs"] == record.inputs() and data["sources"] == record.sources(),
        "source drift",
    )
    require(
        [data["revisions"][a]["commit"] for a in "AB"] == [record.PRIOR, record.NEW],
        "revision drift",
    )
    g = data["programs"]
    require(g["A"].keys() == g["B"].keys() == examples().keys(), "coverage")
    require(
        data["samples"] == [record.report(a, g[a]) for a in "ABBA"], "receipt drift"
    )
    stats = Counter()
    for name, ex in examples().items():
        a, b = (g[arm][name] for arm in "AB")
        declaration(a["sierra"], ex, False)
        declaration(b["sierra"], ex, not ex.control)
        counts = compare(Image(a), Image(b), ex)
        if ex.control:
            require(a == b, "control drift")
            stats["controls"] += 1
            stats["control_pairs"] += counts["pairs"]
        else:
            stats.update(counts)
            stats["changed"] += 1
            stats["single"] += len(groups(ex)) == 1
            stats["groups"] += len(groups(ex))
            stats["mutations"] += mutate(ex, b)
            stats["words_before"] += len(a["words"])
            stats["words_after"] += len(b["words"])
    proof(g["B"])
    return dict(sorted(stats.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    record.TEMP.mkdir(parents=True, exist_ok=True)
    data = json.loads(RECEIPT.read_text())
    print(review(data), flush=True)
    if args.rebuild:
        rebuilt = record.capture()
        for key in ("sources", "samples", "inputs", "programs"):
            require(rebuilt[key] == data[key], "rebuild mismatch: " + key)


if __name__ == "__main__":
    main()
