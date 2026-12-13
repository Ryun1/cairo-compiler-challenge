"""Bind each method's ABI and execute real words for adversarial unsigned and signed callers."""

import argparse
import copy
import re
from collections import Counter

from accounts import groups

from receipts import build, read, require

# isort: split
from execute import Call, P, Root
from machine import Invalid
from routing import declarations, result


def bind(name, group, cases):
    # Root checks the initial entry and decodes the whole module once.
    # The remaining entries share code, but not necessarily an ABI.
    root = Root(group)
    entries = group["entries"]
    funcs = list(declarations(group["sierra"], entries))
    labels = re.findall(r"^([^\n]+)@F([0-9]+)\(", group["named"], re.MULTILINE)
    require(len(entries) == len(labels) >= len(cases), "method count")
    helpers = entries[len(cases)][2]
    require(
        {pc: spec for pc, spec in root.hints.items() if pc >= helpers}
        == {len(group["words"]) - 7: ("AllocSegment", ("cell", "AP", 0))},
        "unexpected helper hint",
    )
    out = {}
    for j, c in enumerate(cases):
        method, ordinal = labels[j]
        require(
            method == f"{name}::{name}::{c.key}" and int(ordinal) == j, "wrong label"
        )
        n = 2 if c.name in ("live", "partial") else 1
        args, output, ops = funcs[j]
        require(
            args == ["RangeCheck", c.ty] + ["u8"] * len(c.slots), "unbound arguments"
        )
        expected = result(c.width, n).replace("i" + str(c.width), c.ty)
        require(output == "RangeCheck, " + expected, "result layout")
        f = copy.copy(root)
        f.args = args[1:]
        f.result = [c.ty] * n
        f.width = 2
        f.tagged = f.has_rc = True
        f.pc = entries[j][2]
        f.end = entries[j + 1][2] if j + 1 < len(entries) else len(group["words"])
        require(f.pc in f.code and f.pc < f.end, "entry offset")
        f.ops = ops
        out[c.key] = f
    return out


def encode(obs):
    error, values, writes = obs
    return (
        None if error is None else int.from_bytes(error.encode(), "big"),
        tuple(v % P for v in values),
        tuple(tuple(x % P for x in segment) for segment in writes),
    )


def run(f, row, truth=1, fault=None):
    vm = Call(f, row, truth)
    vm.pc = f.pc
    vm.fault = fault
    res = vm.run()
    return res, vm


def challenge(f, row, want, vm, stats):
    result, other = run(f, row, P - 1)
    require(result == want and vm.checks == other.checks, "changed nonbinary witness")
    stats["nonbinary"] += 1
    for i, (_, kind) in enumerate(vm.witnesses):
        if kind == "AllocSegment":
            continue
        require(kind in ("TestLessThan", "TestLessThanOrEqual"), "unsupported witness")
        try:
            run(f, row, P - 1, (i, "flip"))
        except Invalid as err:
            if str(err) != "failed RC":
                raise
            stats["flips"] += 1
        else:
            raise ValueError("accepted wrong branch")


def compare(c, a, b):
    stats = Counter(programs=1, words_A=a.end - a.pc, words_B=b.end - b.pc)
    stats["growth"] = int(stats["words_B"] > stats["words_A"])
    examples = {}
    for row in c.inputs():
        obs, index = c.oracle(row)
        want = encode(obs)
        kind = "ok" if not index else "fault"
        stats[kind] += 1
        if obs[2]:
            stats["logged"] += 1
            stats["logged_fault"] += int(bool(index))
        if index and c.lo <= row[0] + sum(c.amounts(row[1:])) <= c.hi:
            stats["hidden"] += 1
        x, old = run(a, row)
        y, new = run(b, row)
        if x != want or y != want:
            raise ValueError((c.key, row, want, x, y))
        for j, vm in zip("AB", (old, new), strict=True):
            stats[kind + "_steps_" + j] += vm.steps
            stats[kind + "_rc_" + j] += len(vm.checks)
        stats[kind + "_faster"] += int(new.steps < old.steps)
        stats[kind + "_slower"] += int(new.steps > old.steps)
        stats[kind + "_more_rc"] += int(len(new.checks) > len(old.checks))
        if index not in examples:
            examples[index] = (old.steps, new.steps, len(old.checks), len(new.checks))
            challenge(a, row, want, old, stats)
            challenge(b, row, want, new, stats)
    require(stats["ok"] > 0 and stats["fault"] > 0, "insufficient coverage")
    return stats, examples


def inspect(data):
    totals = Counter()
    for module, cases in groups().items():
        a, b = [bind(module, data["programs"][arm][module], cases) for arm in "AB"]
        for c in cases:
            try:
                stats, examples = compare(c, a[c.key], b[c.key])
            except Exception as exc:
                raise ValueError("failed " + c.key) from exc
            totals.update(stats)
            print(
                c.key,
                stats["words_A"],
                stats["words_B"],
                examples[None],
                examples.get(1),
                stats["ok_slower"],
                stats["fault_slower"],
                stats["hidden"],
                flush=True,
            )
    require(
        (totals["programs"], totals["ok"], totals["fault"], totals["hidden"])
        == (160, 11191, 16932, 3716),
        "coverage",
    )
    require(
        (totals["flips"], totals["nonbinary"], totals["logged_fault"])
        == (11798, 1712, 80),
        "witness or logging coverage",
    )
    require(
        not any(
            totals[t] for t in ("growth", "ok_slower", "ok_more_rc", "fault_more_rc")
        ),
        "cost regressions",
    )
    require(totals["fault_slower"] == 4890, "early rejection counts changed")
    print("total", dict(sorted(totals.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = read()
    inspect(data)
    if args.rebuild:
        again = build()
        for key in data.keys() - {"machine"}:
            require(again[key] == data[key], "rebuild drift " + key)
