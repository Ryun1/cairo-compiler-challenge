"""Generate source inequalities and typed translation proofs independently."""

from itertools import product

from artifacts import read, require
from reservations import HERE, earlier, groups, more

# isort: split
from dispatch import bind
from edits import normalized
from segments import FILES, check_lines, emit
from typed import decode, inspect

ACCEPT = {
    "fee",
    "charge",
    "twice",
    "mirror",
    "shared",
    "swapfee",
}
PLAN = {
    c.name: [len(c.terms)]
    for cases in {**groups(), **more()}.values()
    for c in cases
    if c.name in ACCEPT
}


def safe(c):
    # Every affine bound attains its extrema on a corner.
    for edge in product((0, 255), repeat=len(c.slots)):
        changes = list(c.amounts(edge))
        sign = 1 if c.terms[0][0] == "+" else -1
        total = sign * sum(changes)
        if any(
            not 0 <= sign * sum(changes[:i]) <= total <= min(c.hi, (1 << 127) - 1)
            for i in range(len(changes) + 1)
        ):
            return False
    return True


def count_checks(f):
    # Small unsigned methods can express overflow as a downcast from
    # a bounded intermediate rather than an overflowing integer libfunc.
    return sum("_overflowing_" in op or op.startswith("downcast<") for op in f.ops)


def guards(c, steps, f):
    sites = [op for op in f.ops if "_overflowing_" in op]
    require(
        count_checks(f) == 1
        and len(sites) == 1
        and sites[0].startswith(c.ty + "_overflowing_"),
        "wrong number of checks " + c.key,
    )
    [(start, end, amount)] = inspect(c, steps, PLAN)
    require((start, end) == (0, len(c.terms)), "wrong region")
    return amount


def extracted(key, cases, a, b):
    fs = [bind(key, p, cases) for p in (a, b)]
    trees = {}
    for c, steps in zip(cases, decode(b["sierra"])):
        left, right = [arm[c.key] for arm in fs]
        different = normalized(left, a) != normalized(right, b)
        require(different == (c.name in ACCEPT), "unexpected change " + c.key)
        if not different:
            continue
        require(safe(c), "invalid region")
        require(count_checks(left) > 1, "unchanged schedule")
        trees[c.key] = guards(c, steps, right)
    require(len(trees) == sum(c.name in ACCEPT for c in cases), "incomplete binding")
    return trees


def proof():
    return [(HERE.parent / p).read_text() for p in FILES] + [
        (HERE.parent / "rebalancecheck/Affine.lean").read_text(),
        (HERE / "Cuts.lean").read_text(),
        "open Billing Subtotal",
        "set_option maxHeartbeats 8000000",
        "set_option maxRecDepth 8192",
    ]


def prove(data, catalog):
    count = 0
    for key, cases in catalog.items():
        lines = proof()
        names = {"Reservation.valid", "Subtotal.check"}
        arms = [earlier.image(data, key, arm) for arm in "AB"]
        values = extracted(key, cases, *arms)
        for c in cases:
            if c.name not in ACCEPT:
                continue
            goal = emit(c, 0, len(c.terms)).replace("Valid ", "Exact ", 1)
            name = "typed_" + c.key
            lines.extend(
                [
                    f"theorem {name} : {goal} {values[c.key].tree} := by",
                    "  apply Subtotal.check",
                    "  · apply Reservation.valid <;> decide +kernel",
                    "  · decide +kernel",
                    "  · decide +kernel",
                    f"#print axioms {name}",
                ]
            )
            names.add(name)
            count += 1
        check_lines("\n".join(lines) + "\n", names)
        print(key, count, "cumulative certificates", flush=True)


if __name__ == "__main__":
    prove(read(), groups())
    prove(read(True), more())
