"""Perturb a reversal's SSA provenance, a CASM operand, a hint and the failure payload."""

from collections import Counter
from dataclasses import replace

from artifacts import read, require
from inspect_cuts import PLAN, guards, safe
from reservations import earlier, groups, more

# isort: split
from dispatch import Invalid, bind, encode, run
from edits import reject_hint
from mutations import corrupt
from typed import decode
from walk import schedules


def exchange(c, steps, f):
    # Keep the same u8 type and swap just one *occurrence* of the
    # reversed amount. The final coefficient changes even when the
    # exchanged program still has nonnegative prefixes and suffixes.
    changed = list(c.terms)
    i = next(
        i for i, t in enumerate(changed) if t[0] != changed[0][0] and t[1:].isalpha()
    )
    t = changed[i]
    changed[i] = t[0] + {"a": "b", "b": "a"}[t[1:]]
    case = replace(c, terms=tuple(changed))
    require(c.slots == case.slots, "different ABI")
    try:
        guards(case, steps, f)
    except Invalid as exc:
        require(str(exc) == "affine mismatch", "unrelated error")
        return "safe_swap" if safe(case) else "unsafe_swap"
    raise ValueError("incorrect attribution accepted")


def message(c, raw, f, key, cases):
    positions = set()
    for pc, instr in f.code.items():
        if not f.pc <= pc < f.end or instr.flags != 4356:
            continue
        pos = pc + instr.imm
        require(f.code[pos].flags == 18438 and pos >= f.end, "unexpected stub")
        positions.add(pos + 1)
    require(positions, "missing helper")
    words = raw["words"].copy()
    for i in positions:
        words[i] += 1
    mutant = bind(key, dict(raw, words=words), cases)[c.key]
    for row in c.inputs():
        expected, site = c.oracle(row)
        if site is None:
            continue
        want = encode(expected)
        require(run(f, row)[0] == want, "original panic")
        observed, vm = run(mutant, row)
        require(
            observed == (want[0] + 1, (), ()) and len(vm.checks) == 1,
            "changed panic accepted",
        )
        return
    raise ValueError("no failing input")


def test(d, catalog, stats):
    for key, cases in catalog.items():
        raw = earlier.image(d, key, "B")
        methods = bind(key, raw, cases)
        for c, steps in zip(cases, decode(raw["sierra"])):
            if c.name not in PLAN:
                continue
            f = methods[c.key]
            guards(c, steps, f)
            stats[exchange(c, steps, f)] += 1
            stats[corrupt(c, raw, f, key, cases)] += 1
            reject_hint(c, f)
            stats["threshold"] += 1
            message(c, raw, f, key, cases)
            stats["payload"] += 1


if __name__ == "__main__":
    stats = Counter()
    with schedules(PLAN):
        test(read(), groups(), stats)
        test(read(True), more(), stats)
    print(dict(stats))
