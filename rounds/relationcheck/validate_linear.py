"""Check two release compilers, retaining adverse and blocked cases."""

import argparse
import json
from collections import Counter

import collect
import products
import replay_linear
import trace_lean
from plan import Flow, require

# isort: split
from wide_vm import Invalid


def mutations(f):
    def patch(pc, value):
        words = f.words.copy()
        words[pc] = value
        return Flow(f.key, dict(f.raw, words=words), True)

    args = (12, -4, 9) + ((0,) if f.flags else ())
    want = replay_linear.oracle(f, args)[0]
    # Replace the result of the final eliminated check with a different
    # typed input. The join's second result, rather than the log, is reused.
    pc = next(pc for pc, i in f.code.items() if i.flags == 8331) - 1 - f.flags
    require(f.code[pc].flags in (18442, 18450), "unknown return")
    copy_c = (18442 << 48) + ((32765 - f.flags) << 32) + (32767 << 16) + 32768
    bad = patch(pc, copy_c)
    require(
        replay_linear.Execution(bad, args).run() != want,
        "wrong success witness survived",
    )
    # Move a successful RC access one slot past its expected cursor.
    good = replay_linear.Execution(f, args)
    good.run()
    rc = min(pc for pc in good.visited if f.code[pc].flags == 16386)
    bad = patch(rc, f.words[rc] + (1 << 32))
    try:
        replay_linear.Execution(bad, args).run()
    except Invalid as err:
        require(str(err) == "nonsequential RC write", "unrelated rejection")
    else:
        raise ValueError("RC hole accepted")
    # Shift one panic label by a byte and force an out-of-body jump.
    p = f.raw["entries"][1][2] + 1
    j = next(pc for pc, i in f.code.items() if i.flags == 2566) + 1
    for reason, index, value in (
        ("panic message", p, f.words[p] + 1),
        ("branch target", j, p - j),
    ):
        try:
            patch(index, value)
        except Invalid as err:
            require(str(err) == reason, "wrong structural rejection")
        else:
            raise ValueError("changed label or jump accepted")
    if f.flags:
        site = next(pc for pc, i in f.code.items() if i.flags == 16384)
        bad = patch(site, f.words[site] + (1 << 32))
        try:
            replay_linear.Execution(bad, args).run()
        except Invalid as err:
            require(str(err) == "log address", "unrelated rejection")
        else:
            raise ValueError("wrong log address accepted")
    return 4 + f.flags


def verify(data):
    collect.verify(data)
    rows = []
    totals = {"changed": Counter(), "controls": Counter(), "products": Counter()}
    for key in sorted(data["inputs"]):
        old, new = (data["programs"][arm][key] for arm in "AB")
        if key.startswith("half_"):
            stats, samples = products.verify(key, old, new)
            print(
                key,
                "words",
                (len(old["words"]), len(new["words"])),
                samples,
                flush=True,
            )
            totals["products"].update(stats)
            continue
        a, b = Flow(key, old, False), Flow(key, new, True)
        changed = a.keep != b.keep
        require((old == new) != changed, "control drift")
        stats, sample = replay_linear.verify(a, b)
        if changed:
            stats["edits"] += mutations(b)
            stats["removed"] += a.keep - b.keep
        stats["words_A"] += len(a.words)
        stats["words_B"] += len(b.words)
        stats["images"] += 1
        print(key, "words", (len(a.words), len(b.words)), "sample", sample, flush=True)
        totals["changed" if changed else "controls"].update(stats)
        rows.append((key, a, b))
    for key, stats in totals.items():
        print(key, dict(sorted(stats.items())), flush=True)
    for width in (8, 16, 32, 64, 128):
        group = [r for r in rows if r[1].w == width]
        print(width, "symbolic paths", trace_lean.check(group), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--rebuild", action="store_true")
    args = p.parse_args()
    d = json.loads((collect.HERE / "images.json").read_text())
    verify(d)
    if args.rebuild:
        other = collect.build()
        for field in ("inputs", "programs", "revisions", "samples", "deps", "scripts"):
            require(other[field] == d[field], "rebuild drift: " + field)
