"""Compare ABI and exact range evidence, then exercise real control paths."""

import argparse
import json
import re
from collections import Counter

from paths import examples
from proof import prove
from record import HERE, NEW, PRIOR, TEMP, capture, inputs, report, sources
from replay import VM, Graph, Invalid, bounds, differential, oracle, require

RECEIPT = HERE / "programs.json"
BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"


def intervals(g):
    """The complete set of emitted bounded types, including demanded joins."""
    case = g.ex
    x = bounds(case.inputs[0])
    seen = set()

    def add(a, b):
        return record((a[0] + b[0], a[1] + b[1]))

    def sub(a, b):
        return record((a[0] - b[1], a[1] - b[0]))

    def join(a, b):
        return record((min(a[0], b[0]), max(a[1], b[1])))

    def record(pair):
        seen.add(pair)
        return pair

    kind = case.kind
    if kind == "limit":
        if g.candidate and not case.extra:
            add(join(x, (case.constant, case.constant)), x)
        return seen
    y = bounds(case.inputs[1])
    pos = sub(x, y)
    if kind == "unsafe":
        return seen
    neg = sub(y, x) if kind == "mixed" else add(x, y)
    if not g.candidate:
        return seen
    z = join(pos, neg)
    if kind == "mixed":
        add(y, z)
    elif kind in ("simple", "left"):
        add(z, x)
    elif kind == "right":
        sub(z, x)
    elif kind == "nested":
        sub(z, join(add(z, x), sub(z, y)))
    elif kind == "literal":
        sub(join(add(z, x), (-111, -111)), y)
    elif kind == "parallel":
        sub(join(sub(y, x), y), z)
    elif kind == "both":
        w = join(x, y)
        add(z, w)
        sub(w, z)
    else:
        raise ValueError(kind)
    return seen


def abi(g, text):
    table = {}
    for k, t in re.findall(
        r"^type \[(\d+)\] = (.+?) \[storable: .*\];$", text, re.MULTILINE
    ):
        require(k not in table, "duplicate type")
        table[k] = t

    def expand(v):
        return re.sub(r"\[(\d+)\]", lambda m: expand(table[m[1]]), v)

    [(lhs, rhs)] = re.findall(
        r"^\[\d+\]@F0\((.*?)\) -> \((.*?)\);$", text, re.MULTILINE
    )
    slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
    require(
        lhs == ", ".join(f"[{i}]: [{t}]" for i, (_, t) in enumerate(slots)),
        "slot order",
    )
    ex = g.ex
    builtins = ["RangeCheck"] if g.has_rc else []
    require(
        [expand(table[t]) for _, t in slots]
        == builtins + list(ex.inputs) + [BOOL] * ex.flags,
        "input types",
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
    require(expand(rhs) == ", ".join(builtins + [result]), "return ABI")
    types = {v for v in table.values() if v.startswith("BoundedInt")}
    require(types == {f"BoundedInt<{a}, {b}>" for a, b in intervals(g)}, "bound set")
    funcs = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    checks = [
        funcs[k]
        for k in re.findall(r"^\[(\d+)\]\(", text, re.MULTILINE)
        if "_overflowing_" in funcs[k]
    ]
    require(
        len(checks) == len(g.elided)
        and all(
            c in {f"{ex.out}_overflowing_{op}_impl" for op in ("add", "sub")}
            for c in checks
        ),
        "check sites",
    )


def mutate(g):
    ex = g.ex
    values = (2, 5, 7)[: len(ex.inputs)]

    def edit(index, value):
        words = g.words.copy()
        words[index] = value
        return Graph(dict(g.raw, words=words), ex, True)

    def detect(other):
        for flags in ex.paths():
            expected, _ = oracle(g, values, flags)
            if VM(other, values + flags).run()[:2] != expected[:2]:
                return
        raise ValueError("mutation preserved every selected result")

    # Force the false edge, or execute both predecessor bodies. Both
    # edits target instruction boundaries and preserve input types.
    jumps = [pc for pc, i in g.code.items() if i.flags == 263]
    require(len(jumps) >= ex.flags, "missing predecessor jumps")
    for pc in g.branches + jumps[: ex.flags]:
        require(g.code[pc].imm > 2, "ineffective branch")
        detect(edit(pc + 1, 2))
    if ex.flags == 2:
        p, q = g.branches
        detect(edit(q, g.words[p]))
    text = re.sub(
        r"= BoundedInt<(-?\d+),",
        lambda m: f"= BoundedInt<{int(m[1]) - 1},",
        g.raw["sierra"],
        count=1,
    )
    try:
        abi(g, text)
    except Invalid as error:
        require(str(error) == "bound set", "unrelated rejection")
    else:
        raise ValueError("type mutation")
    return 2 * ex.flags + (ex.flags == 2) + 1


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
        a, b = (Graph(groups[arm][name], ex, arm == "B") for arm in "AB")
        for g in (a, b):
            abi(g, g.raw["sierra"])
        counts = differential(a, b)
        if ex.shape.before == ex.shape.after:
            require(a.raw == b.raw, "control changed")
            stats["controls"] += 1
            for key in ("pairs", "paths", "panic"):
                stats[f"control_{key}"] += counts[key]
        else:
            stats.update(counts)
            stats["changed"] += 1
            stats["pure"] += not b.has_rc
            stats["sites_removed"] += ex.shape.before - ex.shape.after
            stats["words_before"] += len(a.words)
            stats["words_after"] += len(b.words)
            stats["mutations"] += mutate(b)
    stats["lean_paths"] = prove(groups["B"])
    require(stats["lean_paths"] == stats["paths"], "proof coverage")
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
            require(rebuilt[key] == data[key], "rebuild mismatch: " + key)


if __name__ == "__main__":
    main()
