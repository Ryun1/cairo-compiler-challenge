"""Compare all named roots and policy controls to source semantics and each other."""

import argparse
from collections import Counter, defaultdict

from probes import KINDS, evaluate, helpers
from snapshot_late import OUTPUT, build, read, require, validate

# isort: split
from business import expected, samples
from corpus import relation
from execute import Call, P, Root
from plan import BOOL
from replay_deals import encode
from scenarios import cases


def compare(name, images):
    family, width, *policy = name.split("_")
    w = int(width)
    mode = policy[0] if policy else "probe"
    a, b = (Root(p) for p in images)
    args = [f"i{w}", *([f"i{w // 2}"] * 4), *([f"u{w // 2}"] * 4), BOOL]
    require(
        a.abi == b.abi and a.args == args and a.result == [f"i{w}"] * 4,
        "signature drift",
    )
    require(a.has_rc and b.has_rc and a.tagged and b.tagged, "status contract")
    if family == "ledger":
        actors = cases()
    elif family in KINDS:
        actors = [None]
    else:
        actors = [helpers.DEALS[family]]
    changed = mode == "default" or family in ("posted", "twice")
    status = relation(*images)
    require((status == "changed") == changed, f"unexpected image difference {status}")
    counts = Counter(
        modules=1, words_A=len(images[0]["words"]), words_B=len(images[1]["words"])
    )
    require(counts["words_A"] >= counts["words_B"], "code grew")
    sample = None
    for j, actor in enumerate(actors):
        expected_change = changed and (actor is None or actor.kind in ("mark", "net"))
        callsites = None
        for i, row in enumerate(samples(w)):
            result = (
                evaluate(family, w, row) if actor is None else expected(actor, w, row)
            )
            want = encode(result)
            actual = []
            for arm, p, entry in zip("AB", images, (a, b), strict=True):
                vm = Call(entry, row)
                vm.pc = p["entries"][j][2]
                observed = vm.run()
                if observed != want:
                    raise ValueError((actor, arm, row, want, observed))
                if i in (0, 1, 65, 129):
                    repeat = Call(entry, row, P - 1)
                    repeat.pc = p["entries"][j][2]
                    require(repeat.run() == want, "unexpected nonbinary outcome")
                    counts["nonbinary"] += 1
                counts["steps_" + arm] += vm.steps
                counts["rc_" + arm] += len(vm.checks)
                actual.append(vm)
            before, after = actual
            require(before.checks == after.checks, "RC trace difference")
            if expected_change:
                require(before.steps > after.steps, "unimproved path")
                counts["improved"] += 1
            else:
                require(before.steps == after.steps, "other path changed")
            if i == 0:
                callsites = [
                    sum(1 for pc in vm.visited if root.code[pc].flags == 4356)
                    for vm, root in zip(actual, (a, b), strict=True)
                ]
                if expected_change:
                    require(
                        callsites == [2 if family == "twice" else 1, 0],
                        "call not removed",
                    )
                elif family in KINDS or (
                    actor.kind in ("mark", "net") and mode == "never"
                ):
                    require(
                        callsites[0] == callsites[1] > 0, "control lost helper call"
                    )
                elif actor.kind in ("mark", "net") and mode == "always":
                    require(callsites == [0, 0], "forced-inline gap")
                sample = (before.steps, after.steps, len(before.checks), callsites)
            counts["pairs"] += 1
            counts["normal" if want[0] is None else "panic"] += 1
            if want[2]:
                counts["logged"] += 1
                if want[0] is not None:
                    counts["panic_after_log"] += 1
        require(callsites is not None, "empty run")
    return mode, counts, sample


def verify(data):
    validate(data)
    totals = defaultdict(Counter)
    for name in sorted(data["inputs"]):
        images = [data["programs"][arm][name] for arm in "AB"]
        try:
            mode, counts, sample = compare(name, images)
            closure = None
            if mode == "default":
                forced = name.removesuffix("default") + "always"
                closure = relation(images[1], data["programs"]["A"][forced])
                require(
                    closure != "changed",
                    "default differs from earlier forced-inline code",
                )
        except Exception as err:
            raise ValueError("failed " + name) from err
        print(
            name,
            counts["words_A"],
            counts["words_B"],
            sample,
            closure,
            counts["steps_A"],
            counts["steps_B"],
            flush=True,
        )
        group = ("shared" if name.startswith("ledger_") else "solo") + "_" + mode
        totals[group].update(counts)
    combined = Counter()
    for group, counts in sorted(totals.items()):
        combined.update(counts)
        print(group, dict(sorted(counts.items())))
    print("overall", dict(sorted(combined.items())))
    require(
        (
            combined["modules"],
            combined["pairs"],
            combined["improved"],
            combined["panic_after_log"],
        )
        == (64, 278460, 24480, 3424),
        "unexpected workload coverage",
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--rebuild", action="store_true")
    options = args.parse_args()
    d = read(OUTPUT)
    verify(d)
    if options.rebuild:
        fresh = build()
        for key in d.keys() - {"machine"}:
            require(fresh[key] == d[key], "rebuild drift " + key)
