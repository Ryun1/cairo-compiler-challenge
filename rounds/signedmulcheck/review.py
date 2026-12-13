"""Independent review of typed declarations, computations and changed constraints."""

import argparse
import json
import re
from collections import Counter

from cases import examples, expected
from dynamic import VM, Invalid, Product, bounds, differential, model, require
from prove import prove
from record import HERE, NEW, PRIOR, TEMP, capture, inputs, report, sources

RECEIPT = HERE / "programs.json"
BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"


def intervals(ex):
    args = [bounds(t) for t in ex.inputs]
    seen = set()
    if ex.kind == "select":
        seen.add(args[0])

    def op(x, kind, y):
        if type(y) is int:
            y = (y, y)
            seen.add(y)
        values = [{"m": a * b, "a": a + b, "s": a - b}[kind] for a in x for b in y]
        pair = min(values), max(values)
        if not (kind == "a" and ex.retained):
            seen.add(pair)
        return pair

    expected(ex, args, next(iter(ex.paths())), op)
    return seen


def declarations(ex, raw, candidate):
    table = {}
    text = raw["sierra"]
    for key, t in re.findall(
        r"^type \[(\d+)\] = (.+?) \[storable: .*\];$", text, re.MULTILINE
    ):
        require(key not in table, "duplicate type")
        table[key] = t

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
    builtin = ["RangeCheck"] if ex.checks(candidate) else []
    require(
        [expand(table[t]) for _, t in slots]
        == builtin + list(ex.inputs) + [BOOL] * ex.flags,
        "parameter types",
    )
    field = ex.out
    tag = f"core::integer::{field}"
    wide = f"i{ex.width * 2}"
    if ex.pair:
        other = wide if ex.kind in ("live", "wide") else ex.out
        tag = f"({tag}, core::integer::{other})"
        field = f"Struct<ut@Tuple, {field}, {other}>"
    result = (
        f"Enum<ut@core::panics::PanicResult::<({tag},)>, "
        f"Struct<ut@Tuple, {field}>, Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
    )
    require(expand(rhs) == ", ".join(builtin + [result]), "return ABI")
    if ex.kind == "unsupported":
        return
    changed = candidate and not ex.control
    ranges = intervals(ex) if changed else set()
    require(
        {t for t in table.values() if t.startswith("BoundedInt")}
        == {f"BoundedInt<{lo}, {hi}>" for lo, hi in ranges},
        "range set",
    )
    funcs = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    actual = []
    for key in re.findall(r"^\[(\d+)\]\(", text, re.MULTILINE):
        name = funcs[key]
        if (
            "_overflowing_" in name
            or "_wide_mul" in name
            or name.startswith("downcast")
        ):
            actual.append(expand(name))
        elif name.startswith("bounded_int_"):
            actual.append(name.split("<")[0])
    want = []
    for op in ex.operations:
        name = {"m": "mul", "a": "add", "s": "sub"}[op]
        if changed and not (op == "a" and ex.retained):
            want.append("bounded_int_" + name)
        elif op == "m":
            want.extend([f"{ex.out}_wide_mul", f"downcast<{wide}, {ex.out}>"])
        else:
            want.append(f"{ex.out}_overflowing_{name}_impl")
    require(actual == want, "arithmetic operations")


def mutations(a, b):
    ex = b.ex
    params = (2, 5, 7, 11)[: len(ex.inputs)]
    flags = (1,) * ex.flags
    expected, _ = model(b, params, flags)

    def altered(words):
        bad = Product(dict(b.raw, words=words), ex, True)
        return VM(bad, params + flags).run()[:2]

    # Turn multiplication into addition while retaining its operands.
    # The edited word is legal CASM and ordinarily returns a plausible value.
    n = 0
    for pc, i in b.code.items():
        if i.flags in (18506, 18504, 18502, 18500):
            words = b.words.copy()
            words[pc] -= 32 << 48
            require(altered(words) != expected[:2], "multiplication edit")
            n += 1
    require(n == ex.operations.count("m"), "multiplication count")
    # Suppress the bias of the second downcast comparison, mimicking
    # the ordinary add/sub hint. The edited predicate can look plausible
    # even on every typed success input because it is never executed there.
    cell = "CellRef { register: AP, offset: -2 }"
    biased = (
        "BinOp(BinOpOperand { op: Add, a: "
        + cell
        + ", b: Immediate(BigIntAsHex { value: "
        + str(1 << (ex.width - 1))
        + " }) })"
    )
    text = a.raw["hints"].replace(biased, "Deref(" + cell + ")", 1)
    try:
        Product(dict(a.raw, hints=text), ex, False)
    except Invalid as err:
        require(str(err) == "wrong hint operand", "unrelated rejection")
    else:
        raise ValueError("downcast edit")
    badtext = re.sub(
        r"= BoundedInt<(-?\d+),",
        lambda m: f"= BoundedInt<{int(m[1]) + 1},",
        b.raw["sierra"],
        count=1,
    )
    try:
        declarations(ex, dict(b.raw, sierra=badtext), True)
    except Invalid as err:
        require(str(err) == "range set", "unrelated rejection")
    else:
        raise ValueError("range edit")
    if ex.kind == "live":
        # Expose the checked sum again in place of the preserved wide value.
        words = b.words.copy()
        pc = next(pc for pc, i in b.code.items() if i.flags == 18450 and i.rhs == -16)
        words[pc] += 1 << 32
        require(altered(words) != expected[:2], "wide escape edit")
        n += 1
    return n + 2


def review(data):
    require(data["inputs"] == inputs() and data["sources"] == sources(), "source drift")
    require(
        [data["revisions"][a]["commit"] for a in "AB"] == [PRIOR, NEW], "revision drift"
    )
    groups = data["programs"]
    require(groups["A"].keys() == groups["B"].keys() == examples().keys(), "coverage")
    require(data["samples"] == [report(a, groups[a]) for a in "ABBA"], "receipt drift")
    stats = Counter()
    for name, ex in examples().items():
        before, after = groups["A"][name], groups["B"][name]
        declarations(ex, before, False)
        declarations(ex, after, True)
        if ex.control:
            require(before == after, "control changed")
            stats["controls"] += 1
            if ex.kind == "unsupported":
                stats["static_controls"] += 1
                continue
        a, b = Product(before, ex, False), Product(after, ex, True)
        counts = differential(a, b)
        if ex.control:
            for key in ("pairs", "panic", "bad_hints"):
                stats[f"control_{key}"] += counts[key]
        else:
            stats.update(counts)
            stats["changed"] += 1
            stats["no_rc"] += not b.has_rc
            stats["narrowings"] += ex.operations.count("m")
            stats["removed"] += len(a.checks) - len(b.checks)
            stats["words_before"] += len(a.words)
            stats["words_after"] += len(b.words)
            stats["mutations"] += mutations(a, b)
    stats["lean_paths"] = prove(groups["B"])
    require(stats["lean_paths"] == stats["paths"], "path coverage")
    return dict(sorted(stats.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    TEMP.mkdir(parents=True, exist_ok=True)
    data = json.loads(RECEIPT.read_text())
    print(review(data), flush=True)
    if args.rebuild:
        rebuilt = capture()
        for key in ("sources", "samples", "inputs", "programs"):
            require(data[key] == rebuilt[key], "rebuild mismatch: " + key)


if __name__ == "__main__":
    main()
