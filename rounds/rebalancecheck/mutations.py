"""Invalidate a threshold and a numeric coefficient in every changed CASM image."""

from collections import Counter

from capture_cost import groups, image, read, require
from typed import PLAN
from walk import schedules

# isort: split
from dispatch import bind, encode, run
from edits import reject_hint


def corrupt(c, raw, f, key, cases):
    # Try scale first. Otherwise use the first positive literal loaded
    # before the first guard. All challenge programs have one of these.
    first = min(pc for pc in f.hints if f.pc <= pc < f.end)
    candidates = [
        (pc, i)
        for pc, i in f.code.items()
        if f.pc <= pc < first
        and i.flags in (18438, 18468, 18470, 18502)
        and 1 < i.imm <= c.hi
    ]
    require(candidates, "no eligible coefficient")
    pc, i = next(((p, v) for p, v in candidates if v.flags == 18502), candidates[0])
    words = raw["words"].copy()
    require(words[pc + 1] == i.imm, "wrong operand")
    words[pc + 1] -= 1
    mutant = bind(key, dict(raw, words=words), cases)[c.key]
    for row in c.inputs():
        expected, site = c.oracle(row)
        if site is not None or not all(row[1:]):
            continue
        obs = encode(expected)
        require(run(f, row)[0] == obs, "unmodified image")
        require(run(mutant, row)[0] != obs, "surviving coefficient error " + c.key)
        return "scale" if i.flags == 18502 else "constant"
    raise ValueError("no test input for " + c.key)


def verify(data):
    stats = Counter()
    with schedules(PLAN):
        for key, cases in groups().items():
            raw = image(data, key, "B")
            methods = bind(key, raw, cases)
            for c in cases:
                if c.name not in PLAN:
                    continue
                f = methods[c.key]
                reject_hint(c, f)
                stats["threshold"] += 1
                stats[corrupt(c, raw, f, key, cases)] += 1
    print(dict(stats))


if __name__ == "__main__":
    verify(read())
