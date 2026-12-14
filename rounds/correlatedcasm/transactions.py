"""Count paths independently of proof translation, retaining every slower example class."""

from collections import Counter

from artifacts import read, require
from inspect_cuts import ACCEPT, count_checks, safe
from reservations import earlier, groups, more

# isort: split
from dispatch import bind, compare
from edits import normalized


def run(data, catalog):
    all_stats = {kind: Counter() for kind in ("changed", "control")}
    for key, cases in catalog.items():
        a, b = [earlier.image(data, key, arm) for arm in "AB"]
        left, right = [bind(key, p, cases) for p in (a, b)]
        for c in cases:
            x, y = left[c.key], right[c.key]
            changed = normalized(x, a) != normalized(y, b)
            label = "changed" if changed else "control"
            guards = tuple(count_checks(f) for f in (x, y))
            try:
                stats, examples = compare(c, x, y)
            except Exception as err:
                raise ValueError(c.key) from err
            all_stats[label].update(stats)
            require(changed == (c.name in ACCEPT), "schedule drift " + c.key)
            require(
                bool(stats["hidden"]) != safe(c),
                "missing threshold counterexample " + c.key,
            )
            require(
                not stats["growth"]
                and not stats["ok_slower"]
                and not stats["fault_slower"]
                and not stats["ok_more_rc"]
                and not stats["fault_more_rc"],
                "cost regression " + c.key,
            )
            if c.name in {"shared", "different"}:
                require({None, 1, 2, 5} <= set(examples), "uncovered handler " + c.key)
            if c.name in {"same", "labels", "log"}:
                require(
                    {None, 1, 3} <= set(examples), "missing exact continuation " + c.key
                )
            print(
                c.key,
                label,
                guards,
                stats["words_A"],
                stats["words_B"],
                examples.get(None),
                examples.get(1),
                examples.get(3),
                stats["ok_slower"],
                stats["fault_slower"],
                "valid" if safe(c) else "counterexample",
                stats["hidden"],
                flush=True,
            )
    for kind, stats in all_stats.items():
        print(kind, dict(sorted(stats.items())), flush=True)
    print(
        "module words",
        [sum(len(x["words"]) for x in data["programs"][arm].values()) for arm in "AB"],
    )


if __name__ == "__main__":
    run(read(), groups())
    run(read(True), more())
