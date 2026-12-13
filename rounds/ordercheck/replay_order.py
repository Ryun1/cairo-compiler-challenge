"""Reference outcomes and hostile witnesses over complete public entrypoints."""

import argparse
import copy
import re
from collections import Counter
from itertools import product

from capture_order import PAIRS, pair, read, require
from cases_order import PAIR, cases, expected, methods

# isort: split
from execute import Call, P, Ptr, Root, bounds
from machine import Invalid
from routing import declarations, result


class Runner(Call):
    def run(self):
        f = self.image
        if f.tagged or len(f.result) > 1:
            return super().run()
        while self.step():
            pass
        require(
            not self.fp and not self.debits and not self.reads and not self.segments,
            "unexpected effects",
        )
        if f.has_rc:
            require(
                self.read(self.ap - 2) == Ptr("rc", self.rc + len(self.checks)),
                "bad direct RC",
            )
        else:
            require(not self.checks, "unexpected RC")
        z = self.read(self.ap - 1)
        lo, hi = bounds(f.result[0])
        require(
            type(z) is int and (0 <= z <= hi or P + lo <= z < P), "direct output type"
        )
        return None, (z,), ()


def bind(ty, raw):
    methods_for_ty = methods(ty)
    entries = raw["entries"]
    decls = list(declarations(raw["sierra"], entries))
    names = re.findall(r"^([^\n]+)@F([0-9]+)\(", raw["named"], re.MULTILINE)
    require(len(entries) == len(names) > len(methods_for_ty), "missing roots")
    root = Root(raw)
    payload = len(raw["words"]) - 7
    require(
        {pc: s for pc, s in root.hints.items() if pc >= entries[len(methods_for_ty)][2]}
        == {payload: ("AllocSegment", ("cell", "AP", 0))},
        "unexpected helper",
    )
    functions = {}
    for j, name in enumerate(methods_for_ty):
        module = "checks_" + ty
        label, n = names[j]
        require(
            label == f"{module}::{module}::{name}_{ty}" and int(n) == j, "wrong method"
        )
        args, out, ops = decls[j]
        f = copy.copy(root)
        f.pc = entries[j][2]
        f.end = entries[j + 1][2]
        f.has_rc = args[0] == "RangeCheck"
        f.args = args[int(f.has_rc) :]
        f.result = [ty] * (2 if name in PAIR else 1)
        f.ops = ops
        require(
            f.args == [ty] * 3 and f.pc in f.code and f.pc < f.end, "wrong arguments"
        )
        width = int(ty[1:])
        tagged = result(width, len(f.result)).replace(f"i{width}", ty)
        direct = f"Struct<ut@Tuple, {ty}, {ty}>" if name in PAIR else ty
        prefix = "RangeCheck, " if f.has_rc else ""
        f.tagged = out == prefix + tagged
        require(f.tagged or out == prefix + direct, "unexpected result layout")
        f.width = 2 if f.tagged else len(f.result)
        f.abi = (f.args, f.result, f.tagged)
        functions[name] = f
    return functions


def encode(obs):
    error, result, logs = obs
    return (
        int.from_bytes(error.encode(), "big") if error else None,
        tuple(v % P for v in result),
        tuple(tuple(v % P for v in t) for t in logs),
    )


def run(f, row, truth=1, fault=None):
    vm = Runner(f, row, truth)
    vm.pc = f.pc
    vm.fault = fault
    result = vm.run()
    return result, vm


def challenge(f, row, want, vm, stats):
    result, other = run(f, row, P - 1)
    require(result == want and other.checks == vm.checks, "changed nonbinary witness")
    stats["nonbinary"] += 1
    for j, (_, kind) in enumerate(vm.witnesses):
        if kind == "AllocSegment":
            continue
        require(kind == "TestLessThan", "unknown hint")
        try:
            run(f, row, P - 1, (j, "flip"))
        except Invalid as err:
            if str(err) != "failed RC":
                raise
            stats["flips"] += 1
        else:
            raise ValueError("unexpected acceptance")


def compare(ty, name, a, b, rows, exhaustive):
    require(a.abi == b.abi, "public ABI changed")
    stats = Counter(programs=1, words_A=a.end - a.pc, words_B=b.end - b.pc)
    stats["grew"] = int(stats["words_B"] > stats["words_A"])
    stats["shrank"] = int(stats["words_B"] < stats["words_A"])
    examples = {}
    for row in rows:
        obs = expected(name, ty, row)
        error, _, logs = obs
        want = encode(obs)
        x, left = run(a, row)
        y, right = run(b, row)
        if x != want or y != want:
            raise ValueError((ty, name, row, obs, x, y))
        kind = "normal" if error is None else "panic"
        stats[kind] += 1
        if logs:
            stats["logged_" + kind] += 1
        for arm, vm in zip("AB", (left, right), strict=True):
            stats["steps_" + arm] += vm.steps
            stats["rc_" + arm] += len(vm.checks)
        stats["faster"] += int(left.steps > right.steps)
        stats["slower"] += int(left.steps < right.steps)
        stats["more_rc"] += int(len(left.checks) < len(right.checks))
        stats["less_rc"] += int(len(left.checks) > len(right.checks))
        cost = (left.steps, right.steps, len(left.checks), len(right.checks))
        route = (tuple(sorted(left.visited)), tuple(sorted(right.visited)))
        if route not in examples:
            examples[route] = cost
            challenge(a, row, want, left, stats)
            challenge(b, row, want, right, stats)
    stats["paths"] = len(examples)
    if exhaustive and ty == "u8" and name in ("plus", "minus"):
        for x, y in product(range(256), repeat=2):
            row = x, y, 0
            want = encode(expected(name, ty, row))
            require(run(a, row)[0] == run(b, row)[0] == want, "byte-pair discrepancy")
            stats["byte_pairs"] += 1
    return stats, max(examples.values(), key=lambda r: r[0] - r[1])


def inspect(data, exhaustive=True):
    total = Counter()
    for k in data["inputs"]:
        ty = k.split("_")[1]
        arms = [bind(ty, data["programs"][a][k]) for a in "AB"]
        rows = list(cases(ty))
        for name in methods(ty):
            try:
                stats, example = compare(
                    ty, name, arms[0][name], arms[1][name], rows, exhaustive
                )
            except Exception as exc:
                raise ValueError("at " + name + "_" + ty) from exc
            total.update(stats)
            print(
                name + "_" + ty,
                stats["words_A"],
                stats["words_B"],
                stats["faster"],
                stats["slower"],
                stats["less_rc"],
                stats["more_rc"],
                example,
                flush=True,
            )
    require(
        (total["programs"], total["shrank"], total["normal"], total["panic"])
        == (180, 120, 91620, 10770),
        "case coverage",
    )
    require(
        (total["paths"], total["nonbinary"], total["logged_normal"])
        == (670, 1340, 990),
        "path coverage",
    )
    require(
        total["flips"]
        == (2675 if data["serializer"] == pair("integrated")[0][1] else 2690),
        "missing adverse branches",
    )
    require(not any(total[t] for t in ("grew", "slower", "more_rc")), "adverse costs")
    if exhaustive:
        require(total["byte_pairs"] == 131072, "incomplete byte coverage")
    print(dict(sorted(total.items())), flush=True)
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pair", choices=PAIRS)
    inspect(read(parser.parse_args().pair))
