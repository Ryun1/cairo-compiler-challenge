"""Check actual signed-return bodies, all live effects and blocked controls."""

import argparse
import json
from collections import Counter
from itertools import product
from types import SimpleNamespace

import snapshots
from emit import prove
from graphs import BOOL, PRIVATE, Program, branch_code, require
from invoke import Frame, execute

# isort: split
from wide_vm import Invalid, P

SAMPLE = {
    "calc": (7, -13, 0, 1),
    "read": (-3, 0, 19),
    "quote": (-17, -65539, 3, -118),
    "maybe": (-11, 5, 1),
}


def examples(image):
    yield SAMPLE[image.kind]
    grid = []
    for i, t in enumerate(image.inputs):
        if t == BOOL:
            grid.append((0, 1))
        elif t == "u8":
            grid.append(range(256))
        elif t == "i8" and i == 0:
            grid.append(range(-128, 128))
        else:
            h = 1 << (int(t[1:]) - 1)
            grid.append(
                (-h, -1, 0, 1, h - 1)
                if image.kind == "quote"
                else (-h, 1 - h, -1, 0, 1, h - 2, h - 1)
            )
    yield from product(*grid)


def witness_trials(image, x, frame, expect, counts):
    require(execute(image, x, P - 1)[1] == expect, "nonbinary branch")
    counts["nonbinary"] += 1
    for i, (_, kind) in enumerate(frame.witnesses):
        if kind == "AllocSegment":
            continue
        edits = {
            "DivMod": ("x", "y", "compensate"),
            "WideMul128": ("upper", "lower", "compensate"),
        }.get(kind, ("flip",))
        for edit in edits:
            try:
                Frame(image, x, P - 1, (i, edit)).run()
            except Invalid as err:
                require(
                    str(err) in ("failed RC", "inconsistent memory"),
                    "unrelated failure",
                )
                counts["bad_" + kind] += 1
            else:
                raise ValueError("invalid hint accepted")


def compare(key, a, b):
    counts = Counter()
    seen = set()
    labels = set()
    for i, x in enumerate(examples(a)):
        first, old = execute(a, x)
        second, new = execute(b, x)
        require(old[:2] == new[:2], "ABI change")
        require(
            (first.log, first.accesses) == (second.log, second.accesses),
            "mutable effect changed",
        )
        observed = [s.removeprefix("private_") for s in second.calls]
        require(
            [s for s in first.calls if s != "magnitude"] == observed,
            "dynamic call route",
        )
        if b.changed:
            require(
                all(s.startswith("private_") for s in second.calls), "wide dispatch"
            )
        if not i:
            print(
                key,
                "words",
                (len(a.words), len(b.words)),
                "instructions",
                (first.steps, second.steps),
                "RC",
                (len(old[2]), len(new[2])),
                flush=True,
            )
        if i < 6 or i % 359 == 0:
            witness_trials(a, x, first, old, counts)
            if b.has_rc:
                witness_trials(b, x, second, new, counts)
        if old[0] is not None:
            counts["panic"] += 1
            labels.add(old[0])
        if b.kind == "read":
            counts["logs"] += 1
        if b.kind == "quote":
            counts["annual"] += 1
        counts["pairs"] += 1
        counts["negative_cells"] += sum(v > P // 2 for v in new[1])
        counts["rc_A"] += len(old[2])
        counts["rc_B"] += len(new[2])
        counts["steps_A"] += first.steps
        counts["steps_B"] += second.steps
        seen.update(second.visited)
    require(len(labels) == (2 if b.kind == "maybe" else 0), "panic coverage")
    if b.changed:
        reachable = set()
        for role in ["entry"] + ["private_" + n for n in PRIVATE[b.kind]]:
            start = b.pc[role]
            reachable.update(
                pc for pc in b.code if start <= pc < start + len(b.body(role))
            )
        require(
            seen <= reachable
            and len(reachable - seen) == (8 if b.kind == "read" else 0),
            "candidate coverage",
        )
        counts["visited"] += len(seen)
        counts["caller_and_helpers"] += len(reachable)
        counts["words_A"] += len(a.words)
        counts["words_B"] += len(b.words)
    return counts


def edits(image):
    counts = Counter()

    def mutated(pc, replacement):
        words = image.words.copy()
        words[pc] = replacement
        return words

    def raw(pc, replacement):
        words = mutated(pc, replacement)
        return SimpleNamespace(
            **(vars(image) | {"words": words, "code": branch_code(words)})
        )

    entry_calls = [
        pc
        for pc, i in image.code.items()
        if pc < len(image.body("entry")) and i.flags == 4356
    ]
    for pc in entry_calls:
        original = image.role[pc + image.code[pc].imm]
        if not original.startswith("private_"):
            continue
        target = image.pc[original.removeprefix("private_")]
        try:
            Program(
                image.name, dict(image.raw, words=mutated(pc + 1, target - pc)), True
            )
        except Invalid as err:
            require(str(err) == "wrong call dispatch", "unrelated failure")
            counts["reroutes"] += 1
        else:
            raise ValueError("untyped call accepted")
    [product_pc] = [pc for pc, i in image.code.items() if i.flags in (18512, 18504)]
    seed = SAMPLE[image.kind]
    want = Frame(image, seed).run()
    broken = raw(product_pc, image.words[product_pc] - (32 << 48))
    require(Frame(broken, seed).run() != want, "lost product survived")
    counts["lost_products"] += 1
    if image.kind == "read":
        site = image.pc["private_observed"]
        for p in (0, 1):
            indexes = [
                pc + 1
                for pc, i in image.code.items()
                if site <= pc < site + len(image.body("private_observed"))
                and i.flags == 18470
            ]
            require(len(indexes) == 2, "array update")
            x = (-3, p, 19)
            require(
                Frame(raw(indexes[p], 2), x).run() != Frame(image, x).run(),
                "wrong array length survived",
            )
            counts["log_lengths"] += 1
    return counts


def verify(data):
    totals = {True: Counter(), False: Counter()}
    changed = []
    for name in sorted(data["inputs"]):
        a, b = [Program(name, data["programs"][arm][name], arm == "B") for arm in "AB"]
        a.compare(b)
        stats = totals[b.changed]
        stats.update(compare(name, a, b))
        if b.changed:
            changed.append(b)
            stats.update(edits(b))
    totals[True].update(prove(changed))
    for key, stats in totals.items():
        print("changed" if key else "controls", dict(sorted(stats.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    d = json.loads(snapshots.SNAP.read_text())
    snapshots.verify(d)
    verify(d)
    if args.rebuild:
        fresh = snapshots.build()
        for k in ("inputs", "deps", "programs", "samples", "revisions", "scripts"):
            require(d[k] == fresh[k], "rebuild mismatch " + k)
