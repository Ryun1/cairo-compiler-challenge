"""Compare each path, including the individual rejections that became more expensive."""

from collections import Counter

from capture_cost import groups, image, read, receipts, require

# isort: split
from dispatch import bind, compare, encode, run


def rejected(c, original, before, after):
    stats = Counter()
    for row in c.inputs():
        answer, site = c.oracle(row)
        if site is None:
            continue
        stats["faults"] += 1
        expected = encode(answer)
        steps = []
        for f in (original, before, after):
            result, vm = run(f, row)
            require(result == expected, "earlier image divergence")
            steps.append(vm.steps)
        x, y, z = steps
        if y > x:
            stats["prior"] += 1
            if z <= x:
                stats["restored"] += 1
            elif z < y:
                stats["partial"] += 1
            elif z == y:
                stats["still"] += 1
            else:
                stats["worse"] += 1
            stats["prior_excess"] += y - x
        if z > x:
            stats["current"] += 1
            stats["overhead_" + str(z - x)] += 1
            stats["on_" + c.name] += 1
            stats["current_excess"] += z - x
            stats["new"] += int(y <= x)
    return stats


def review(data):
    archive = receipts.read()["programs"]["A"]
    old = Counter()
    outcomes = {"prior": Counter(), "extra": Counter()}
    for key, cases in groups().items():
        catalog = "prior" if key in archive else "extra"
        before, after = [bind(key, image(data, key, arm), cases) for arm in "AB"]
        if catalog == "prior":
            first = bind(key, archive[key], cases)
        for c in cases:
            try:
                stats, examples = compare(c, before[c.key], after[c.key])
                outcomes[catalog].update(stats)
                require(
                    not stats["ok_slower"]
                    and not stats["fault_slower"]
                    and not stats["growth"],
                    "repricing regression",
                )
                delta = Counter()
                if catalog == "prior":
                    delta = rejected(c, first[c.key], before[c.key], after[c.key])
                    old.update(delta)
            except Exception as exc:
                raise ValueError("at " + c.key) from exc
            print(
                c.key,
                stats["words_A"],
                stats["words_B"],
                examples[None],
                examples.get(1),
                stats["ok_slower"],
                stats["fault_slower"],
                delta["prior"],
                delta["current"],
                flush=True,
            )
    for name, stats in outcomes.items():
        print(name, dict(sorted(stats.items())), flush=True)
    print("prior faults", dict(sorted(old.items())))
    require(old["prior"] == 4890 and old["faults"] == 16932, "wrong prior population")


if __name__ == "__main__":
    review(read())
