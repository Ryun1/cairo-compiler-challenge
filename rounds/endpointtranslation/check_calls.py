"""Replay generated endpoints, force invalid witnesses, and check symbolic paths."""

import argparse
import copy
import itertools
import json
import random
from collections import Counter

from snapshot import IMAGE, build, verify
from word_cases import Case, Frame, Image, model

# isort: split
from evaluate import Invalid, P, alternatives
from prove_calls import prove
from wide_vm import branch_code, require


def inputs(ex):
    n = ex.n
    if ex.arg == 8 and not ex.product:
        yield from ((v,) for v in range(-n, n))
        return
    grid = (-n, -n + 1, -1, 0, 1, n - 2, n - 1)
    yield from itertools.product(grid, repeat=ex.arity)
    rng = random.Random(372847 + ex.w)
    for _ in range(64):
        yield tuple(rng.randrange(-n, n) for _ in range(ex.arity))


def forced(image, row, bits, expected, stats):
    if not bits:
        return
    require(Frame(image, row, P - 1).run() == expected, "nonbinary status")
    stats["nonbinary"] += 1
    for bad in alternatives(bits):
        try:
            Frame(image, row, P - 1, bad).run()
        except Invalid as e:
            require(str(e) == "failed RC", "unrelated failure")
            stats["bad_witness"] += 1
        else:
            raise ValueError("wrong witness survived")


def corrupt(image, row, expected, stats):
    ex = image.ex

    def literal(value):
        (pc,) = [
            p for p, i in image.code.items() if i.imm == value and i.flags == 18438
        ]
        return pc + 1

    (branch,) = image.jnz
    edits = {"endpoint": branch - 1}
    if ex.pair:
        edits.update(wrapped=literal(-ex.h if ex.upper else ex.h - 1), flag=literal(1))
    else:
        edits["message"] = literal(expected[0])
    for kind, site in edits.items():
        edited = copy.copy(image)
        words = image.words.copy()
        words[site] += -1 if kind == "flag" else 1
        edited.code = branch_code(words)
        require(Frame(edited, row).run()[:2] != expected[:2], "silent edit " + kind)
        stats[kind + "_edit"] += 1


def compare(a, b):
    ex = a.ex
    normal = {}
    stats = Counter(images=1, words_A=len(a.words), words_B=len(b.words))
    observed = set()
    seen = [set(), set()]
    for row in inputs(ex):
        z, h = ex.value(row), ex.h
        status = 1 if z < -h else 2 if z >= h else 0
        if status:
            observed.add(z)
        va, vb = Frame(a, row), Frame(b, row)
        left, ba = model(a, row)
        right, bb = model(b, row)
        require(
            left[:2] == right[:2] and va.run() == left and vb.run() == right,
            "signed result or RC",
        )
        require(va.bits == ba and vb.bits == bb, "comparison direction")
        seen[0].update(va.visited)
        seen[1].update(vb.visited)
        if status not in normal:
            normal[status] = (va.steps, vb.steps, len(va.checks), len(vb.checks))
            forced(a, row, ba, left, stats)
            forced(b, row, bb, right, stats)
            if status and not b.has_rc:
                corrupt(b, row, right, stats)
        stats.update(
            pairs=1,
            above=int(status == 2),
            below=int(status == 1),
            panics=int(bool(status and not ex.pair)),
            wrapped=int(bool(status and ex.pair)),
        )
    expected = {ex.limit}
    if abs(ex.bias) == 2:
        expected.add(ex.limit + (1 if ex.upper else -1))
    require(observed == expected and 0 in normal, "missed endpoint")
    stats.update(
        visited_A=len(seen[0]),
        visited_B=len(seen[1]),
        instructions_A=len(a.code),
        instructions_B=len(b.code),
    )
    if not b.has_rc:
        require(seen[1] == set(b.code), "candidate coverage gap")
    return normal, stats


def check(d):
    verify(d)
    groups = {"changed": Counter(), "pretrimmed": Counter(), "two_outliers": Counter()}
    traces = {}
    for key in sorted(d["inputs"]):
        ex = Case(key)
        a, b = [Image(ex, d["programs"][arm][key], arm == "B") for arm in "AB"]
        if not ex.changed:
            require(d["programs"]["A"][key] == d["programs"]["B"][key], "control drift")
        samples, stats = compare(a, b)
        group = (
            "changed"
            if ex.changed
            else "pretrimmed"
            if not b.has_rc
            else "two_outliers"
        )
        groups[group].update(stats)
        print(key, (len(a.words), len(b.words)), samples, flush=True)
        traces.setdefault(ex.w, []).append((key, a, b))
    for key, group in groups.items():
        print(key, dict(sorted(group.items())), flush=True)
    for width, rows in sorted(traces.items()):
        paths = prove(rows)
        require(paths == (36 if width == 8 else 66), "symbolic path coverage")
        print(width, "symbolic paths", paths, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    d = json.loads(IMAGE.read_text())
    check(d)
    if args.rebuild:
        fresh = build()
        for k in ("inputs", "programs", "revisions", "samples", "deps", "scripts"):
            require(d[k] == fresh[k], "rebuild drift " + k)
