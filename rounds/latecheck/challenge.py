"""Challenge branch witnesses, operand identity, charging order and the first fault."""

from collections import Counter

from snapshot_late import OUTPUT, helpers, read, require, validate

# isort: split
from business import expected, samples
from evaluate import Invalid, alternatives
from execute import Call, P, Root
from replay_deals import encode
from scenarios import WIDTHS


def mutation(raw, pc, delta):
    words = raw["words"].copy()
    words[pc] += delta
    return Root(dict(raw, words=words))


def run(entry, row):
    vm = Call(entry, row)
    result = vm.run()
    return vm, result


def changes(raw, kind, w):
    entry = Root(raw)
    row = next(samples(w))
    vm, correct = run(entry, row)
    require(
        correct == encode(expected(helpers.DEALS[kind], w, row)) and correct[0] is None,
        "bad probe",
    )
    first = entry.code[0]
    require(
        (first.flags, first.lhs, first.rhs) == (18506, -11, -10), "wrong multiplication"
    )
    require(
        run(mutation(raw, 0, 1 << 32), row)[1] != correct, "swapped factor admitted"
    )
    charged = min(pc for pc in vm.visited if entry.code[pc].flags == 16386)
    try:
        run(mutation(raw, charged, 1 << 32), row)
    except Invalid as err:
        require(str(err) == "nonsequential RC write", "incorrect mutation failure")
    else:
        raise ValueError("skipped RC accepted")
    high = ((1 << (w - 1)) - 1, *row[1:])
    failure, out = run(entry, high)
    require(
        out == encode(expected(helpers.DEALS[kind], w, high)) and out[0] is not None,
        "missing failure",
    )
    (site,) = [pc for pc in failure.visited if entry.code[pc].imm == out[0]]
    require(
        run(mutation(raw, site + 1, 1), high)[1][0] != out[0], "bad panic data accepted"
    )
    count = 3
    if kind == "net":
        (site,) = [pc for pc in vm.visited if entry.code[pc].flags == 519]
        require(
            run(mutation(raw, site + 1, 2 - entry.code[site].imm), row)[1] != correct,
            "wrong side accepted",
        )
        count += 1
    return count


def challenges(images):
    counts = Counter()
    for w in WIDTHS:
        for kind in ("mark", "net"):
            raw = images[f"{kind}_{w}_default"]
            counts["word_changes"] += changes(raw, kind, w)
            entry = Root(raw)
            seen = set()
            for row in samples(w):
                vm, out = run(entry, row)
                key = (row[-1], tuple(vm.bits))
                if key in seen:
                    continue
                seen.add(key)
                require(
                    out == encode(expected(helpers.DEALS[kind], w, row)),
                    "unexpected source outcome",
                )
                require(Call(entry, row, P - 1).run() == out, "bad nonbinary flag")
                counts["legal"] += 1
                for bad in alternatives(vm.bits):
                    wrong = Call(entry, row, P - 1)
                    wrong.force = bad
                    try:
                        wrong.run()
                    except Invalid as err:
                        require(str(err) == "failed RC", "unrelated failure")
                        counts["invalid"] += 1
                    else:
                        raise ValueError("invalid witness accepted")
    print(dict(sorted(counts.items())))
    require(
        counts == Counter(invalid=372, legal=86, word_changes=28), "challenge coverage"
    )


if __name__ == "__main__":
    d = read(OUTPUT)
    validate(d)
    challenges(d["programs"]["B"])
