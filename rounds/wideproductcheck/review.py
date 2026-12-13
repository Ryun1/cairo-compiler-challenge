"""Verify complete baseline and candidate images across two independent deltas."""

import argparse
import json
import re
from collections import Counter
from dataclasses import replace

import record
import tail
from certify import prove
from exercise import boundaries, changes, compare
from kernels import examples
from wide_vm import Program, require, validate

BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"


def abi(p):
    text = p.raw["sierra"]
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
    builtin = ["RangeCheck"] if p.has_rc else []
    require(
        [expand(table[t]) for _, t in slots]
        == builtin + list(p.ex.inputs) + [BOOL] * p.ex.flags,
        "parameter types",
    )
    tag = "core::integer::i128"
    field = "i128"
    if p.ex.pair:
        tag = f"({tag}, {tag})"
        field = "Struct<ut@Tuple, i128, i128>"
    result = (
        f"Enum<ut@core::panics::PanicResult::<({tag},)>, "
        f"Struct<ut@Tuple, {field}>, Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>>"
    )
    require(expand(rhs) == ", ".join(builtin + [result]), "return ABI")
    funcs = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    body = text.split("F0:")[1].split("F1:")[0]
    calls = [funcs[k] for k in re.findall(r"^\[(\d+)\]\(", body, re.MULTILINE)]
    removed = p.ex.modes[0][: len(p.ex.modes[0]) - len(p.mode)]
    actual = [v.split("<")[0] for v in calls if v.startswith("bounded_int_")]
    require(
        actual
        == ["bounded_int_" + {"m": "mul", "s": "sub", "a": "add"}[c] for c in removed],
        "bounded operations",
    )
    ordinary = [v for v in calls if "_overflowing_" in v]
    require(
        ordinary
        == [
            f"i128_overflowing_{'add' if c == 'a' else 'sub'}_impl"
            for c in p.mode
            if c != "m"
        ],
        "remaining checks",
    )


def review(data, follow=False):
    recorder = tail if follow else record
    require(
        data["inputs"] == recorder.inputs() and data["sources"] == record.sources(),
        "source drift",
    )
    require(
        [data["revisions"][a]["commit"] for a in "AB"]
        == [recorder.PRIOR, recorder.NEW],
        "revision drift",
    )
    g = data["programs"]
    require(g["A"].keys() == g["B"].keys() == examples().keys(), "coverage")
    require(
        data["samples"] == [record.report(a, g[a]) for a in "ABBA"], "receipt drift"
    )
    stats = Counter()
    helpers = {}
    changed = {}
    for name, case in examples().items():
        ex = replace(case, accept_tail=follow)
        a = Program(g["A"][name], case, follow)
        b = Program(g["B"][name], ex, True)
        for p in (a, b):
            abi(p)
            validate(p, helpers)
        counts = compare(a, b)
        if a.mode == b.mode:
            require(a.raw == b.raw, f"control changed: {name}")
            stats["controls"] += 1
            if ex.tail and not ex.control:
                stats["missed_tails"] += 1
            for key, value in counts.items():
                stats["control_" + key] += value
        else:
            stats.update(counts)
            changed[name] = ex
            stats["removed_products"] += a.mode.count("m") - b.mode.count("m")
            stats["pure"] += not b.mode
            stats["words_before"] += len(a.words)
            stats["words_after"] += len(b.words)
            stats["edits"] += changes(b)
        if name == "full":
            stats["boundary_edits"] += boundaries(b)
    variants = {"", "sub"} if follow else {"", "add", "sub"}
    require(helpers.keys() == variants, "helper variants")
    stats["helper_words"] = sum(len(x) for x in helpers.values())
    stats["changed"] = len(changed)
    stats["proofs"] = prove(g["B"], helpers, changed)
    require(stats["proofs"] == stats["paths"], "proof coverage")
    return dict(sorted(stats.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--tail", action="store_true")
    args = parser.parse_args()
    record.TEMP.mkdir(parents=True, exist_ok=True)
    file = tail.OUTPUT if args.tail else record.HERE / "programs.json"
    data = json.loads(file.read_text())
    if args.tail:
        earlier = json.loads((record.HERE / "programs.json").read_text())
        require(earlier["programs"]["B"] == data["programs"]["A"], "intervening change")
    print(review(data, args.tail), flush=True)
    if args.rebuild:
        fresh = (tail if args.tail else record).capture()
        for key in ("sources", "samples", "inputs", "programs"):
            require(fresh[key] == data[key], "rebuild mismatch: " + key)


if __name__ == "__main__":
    main()
