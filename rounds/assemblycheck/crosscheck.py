"""Reject integration regressions in typed layouts, direct outcomes, logs and failure data."""

import argparse
import json
from collections import Counter, defaultdict

from corpus import RECEIPT, classes, hash_of, relation, require, typed
from execute import Call, P, Root, samples
from scan import build, verify

TRACE = "447454df5c2e2be0567792c30e7eb6b4cb48699be6d3606bf0e8be06023804e1"


def compare(ref, case, before, after, mode):
    prior, new = Root(before), Root(after)
    require(prior.abi == new.abi, "source ABI drift")
    changed = mode == "changed"
    rows = samples(prior, case.digest, dense=changed)
    stats = Counter(
        programs=1, words_A=len(before["words"]), words_B=len(after["words"])
    )
    digest = []
    for i, row in enumerate(rows):
        old = Call(prior, row)
        current = Call(new, row)
        a, b = old.run(), current.run()
        if a != b:
            raise ValueError(f"{ref} {row} returned {a} vs {b}")
        if not changed:
            require(
                old.steps == current.steps
                and old.checks == current.checks
                and old.witnesses == current.witnesses,
                "nonidentical machine traces",
            )
        if changed or i in (0, 1):
            for entry, result in ((prior, a), (new, b)):
                if entry.hints:
                    require(
                        Call(entry, row, P - 1).run() == result,
                        "nonbinary flag mismatch",
                    )
                    stats["nonbinary"] += 1
        stats["pairs"] += 1
        stats["panic" if a[0] is not None else "normal"] += 1
        if len(a[2]):
            stats["logs"] += 1
        for tag, left, right in (
            ("steps", old.steps, current.steps),
            ("rc", len(old.checks), len(current.checks)),
        ):
            stats[tag + "_A"] += left
            stats[tag + "_B"] += right
            if left < right:
                stats[tag + "_worse"] += 1
            elif left > right:
                stats[tag + "_better"] += 1
        digest.append((row, a, old.steps, current.steps, old.checks, current.checks))
    return stats, hash_of(digest)


def verify_replay(d):
    cases, prior, new = verify(d)
    families = defaultdict(Counter)
    outcomes = defaultdict(Counter)
    results = {}
    for ref, c in cases.items():
        try:
            a, b = prior[ref], new[c.digest]
            before, after = typed(a), typed(b)
            state = relation(a, b)
            if state != "changed":
                require(before == after, "typed boundary changed")
            counts, digest = compare(ref, c, a, b, state)
        except Exception as err:
            raise ValueError("replay failed " + ref) from err
        families[c.suite][state] += 1
        outcomes[state].update(counts)
        results[ref] = [state, digest]
        if state in ("changed", "same_machine"):
            print(ref, state, dict(sorted(counts.items())), flush=True)
    for suite, counts in families.items():
        print(suite, dict(sorted(counts.items())))
    for state, counts in outcomes.items():
        print(state, dict(sorted(counts.items())))
    print("distinct integrated classes", len(classes(cases)))
    value = hash_of(results)
    print("typed trace digest", value)
    require(value == TRACE, "typed trace drift")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    record = json.loads(RECEIPT.read_text())
    verify_replay(record)
    if args.rebuild:
        fresh = build()
        for key in record.keys() - {"machine"}:
            require(fresh[key] == record[key], "build drift " + key)
