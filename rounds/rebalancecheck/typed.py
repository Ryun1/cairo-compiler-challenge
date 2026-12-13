"""Reconstruct typed arithmetic at each surviving check without optimizer metadata."""

import re
from collections import Counter
from dataclasses import dataclass, replace

from capture_cost import EXTRA, groups, image, read, require

# isort: split
from dispatch import Invalid, bind
from edits import normalized
from signed_paths import ENDS

PLAN = {**ENDS, **{k: [len(v)] for k, v in EXTRA.items()}, "falsepeak": [1, 2, 7]}
LIMIT = (1 << 127) - 1


def decode(si):
    types = dict(
        re.findall(r"^type \[(\d+)\] = (.+?) \[storable: .*\];$", si, re.MULTILINE)
    )
    ops = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", si, re.MULTILINE))

    def expand(s):
        return re.sub(r"\[(\d+)\]", lambda m: expand(types[m[1]]), s)

    for i, body in enumerate(re.split(r"^F\d+:$", si, flags=re.MULTILINE)[1:]):
        steps = []
        for line in body.strip().splitlines():
            m = re.fullmatch(r"\[(\d+)\]\(([^)]*)\) (.*);", line)
            if not m:
                break
            op = expand(ops[m[1]])
            branch = "_overflowing_" in op
            if branch:
                tail = (
                    r"\{ fallthrough\(([^)]*)\)(?: F" + str(i) + r"_B\d+\([^)]+\))+ \}"
                )
            else:
                tail = r"-> \(([^)]*)\)"
            dest = re.fullmatch(tail, m[3])
            if not dest:
                break

            def ids(raw):
                if not raw:
                    return []
                return [int(re.fullmatch(r"\[(\d+)\]", x)[1]) for x in raw.split(", ")]

            steps.append((op, ids(m[2]), ids(dest[1])))
            if op.startswith("struct_construct"):
                break
        yield steps


@dataclass(frozen=True)
class Value:
    ty: str
    lo: int
    hi: int
    form: tuple
    tree: str


def bounded(lo, hi):
    return f"BoundedInt<{lo}, {hi}>"


def literal(op, c):
    t, n = re.fullmatch(r"const_as_immediate<Const<(.+), (\d+)>>", op).groups()
    n = int(n)
    require(t in (bounded(n, n), c.ty) and n <= min(c.hi, LIMIT), "bad literal")
    return Value(t, n, n, (0, 0, n), f"(.lit {n})")


def combine(op, x, y, limit):
    kind = op.split("<")[0].removeprefix("bounded_int_")
    require(op == f"bounded_int_{kind}<{x.ty}, {y.ty}>", "wrong generic operands")
    for p in (x, y):
        require(
            p.ty == bounded(p.lo, p.hi) or p.ty == "u8" and (p.lo, p.hi) == (0, 255),
            "wrong bounds",
        )
    if kind in ("add", "sub"):
        sign = 1 if kind == "add" else -1
        lo, hi = (x.lo + y.lo, x.hi + y.hi) if sign == 1 else (x.lo - y.hi, x.hi - y.lo)
        form = tuple(a + sign * b for a, b in zip(x.form, y.form, strict=True))
        tree = f"(.{kind} {x.tree} {y.tree})"
    else:
        require(
            kind == "mul" and y.tree == f"(.lit {y.hi})" and y.lo == y.hi,
            "nonconstant factor",
        )
        lo, hi = x.lo * y.lo, x.hi * y.hi
        form = tuple(a * y.hi for a in x.form)
        tree = f"(.scale {x.tree} {y.hi})"
    require(0 <= lo <= hi <= limit, "unrepresentable subtotal")
    return Value(bounded(lo, hi), lo, hi, form, tree)


def target(c, start, end):
    # Independently interpolate at zero and the two unit vectors over exact integers.
    def delta(a, b):
        xs = [{"a": a, "b": b}[slot] for slot in c.slots]
        return (1 if c.terms[start][0] == "+" else -1) * sum(
            list(c.amounts(xs))[start:end]
        )

    k = delta(0, 0)
    return delta(1, 0) - k, delta(0, 1) - k, k


def inspect(c, steps, plan=PLAN):
    ends = plan[c.name]
    rc = "RangeCheck"
    balance = "opening"
    env = {0: rc, 1: balance}
    for i, s in enumerate(c.slots, 2):
        env[i] = Value("u8", 0, 255, (int(s == "a"), int(s == "b"), 0), "." + s)
    guards = []
    limit = min(c.hi, LIMIT)
    for op, args, outputs in steps:
        inputs = [env.pop(v) for v in args]
        if op == "branch_align":
            require(not inputs and not outputs, "invalid alignment")
            continue
        if op.startswith("struct_construct"):
            require(
                op == f"struct_construct<Struct<ut@Tuple, {c.ty}>>"
                and inputs == [balance]
                and list(env.values()) == [rc],
                "wrong return value",
            )
            require(
                len(guards) == len(ends) and ends[-1] == len(c.terms), "guards missing"
            )
            return guards
        if "_overflowing_" in op:
            index = len(guards)
            end = ends[index]
            start = ends[index - 1] if index else 0
            direction = c.terms[start][0]
            sign = "add" if direction == "+" else "sub"
            suffix = "_impl" if c.signed else ""
            require(
                op == f"{c.ty}_overflowing_{sign}{suffix}"
                and direction == c.terms[end - 1][0],
                "wrong check",
            )
            old, x, y = inputs
            require(
                (old, x) == (rc, balance) and y.ty == c.ty,
                "wrong accumulator or cursor",
            )
            require(y.form == target(c, start, end), "affine mismatch")
            guards.append((start, end, y))
            rc, balance = f"rc{end}", f"balance{end}"
            new = [rc, balance]
        elif op.startswith("const_as_immediate"):
            require(not inputs, "literal args")
            new = [literal(op, c)]
        elif op.startswith("bounded_int_"):
            x, y = inputs
            new = [combine(op, x, y, limit)]
        else:
            (x,) = inputs
            if op == f"upcast<{x.ty}, {c.ty}>":
                require(
                    0 <= x.lo <= x.hi <= limit and x.ty in ("u8", bounded(x.lo, x.hi)),
                    "bad widening",
                )
                new = [replace(x, ty=c.ty)]
            else:
                copies = {
                    f"{k}<{x.ty}>": n
                    for k, n in (("drop", 0), ("dup", 2), ("store_temp", 1))
                }
                require(op in copies, "unexpected operation " + op)
                new = [x] * copies[op]
        for v, value in zip(outputs, new, strict=True):
            require(v not in env, "overwriting live SSA")
            env[v] = value
    raise ValueError("no return")


def checks(key, cases, p):
    methods = bind(key, p, cases)
    result = {}
    for c, steps in zip(cases, decode(p["sierra"])):
        if c.name not in PLAN:
            continue
        expected = [
            op.split("<")[0]
            for op in methods[c.key].ops
            if "_overflowing_" in op or op.startswith("bounded_int_")
        ]
        observed = [
            op.split("<")[0]
            for op, _, _ in steps
            if "_overflowing_" in op or op.startswith("bounded_int_")
        ]
        require(observed == expected, "unsupported branch")
        try:
            result[c.key] = inspect(c, steps)
        except Exception as exc:
            raise ValueError(c.key) from exc
    require(len(result) == sum(c.name in PLAN for c in cases), "missing method")
    return methods, result


def challenge(c, steps):
    # A type-correct operand exchange on distinct SSA parameters must be
    # detected when the result depends on their order. Otherwise move the
    # largest literal by one, without adjusting the downstream consumers.
    if len(c.slots) == 2 and any(
        target(c, a, b)[0] != target(c, a, b)[1]
        for a, b in zip([0] + PLAN[c.name], PLAN[c.name])
    ):

        def swap(ids):
            return [{2: 3, 3: 2}.get(i, i) for i in ids]

        mutation = [(op, swap(src), swap(dst)) for op, src, dst in steps]
        mode = "swap"
    else:
        nums = [
            literal(op, c).hi
            for op, _, _ in steps
            if op.startswith("const_as_immediate")
        ]
        n = max(nums)
        # Replacing a singleton throughout only one use can leave a
        # downstream type stale. Test value corruption independently.
        j = next(
            i
            for i, (op, _, _) in enumerate(steps)
            if op.startswith("const_as_immediate") and literal(op, c).hi == n
        )
        op, src, dst = steps[j]
        mutation = steps.copy()
        mutation[j] = (op.replace(str(n), str(n - 1)), src, dst)
        mode = "literal"
    try:
        inspect(c, mutation)
    except Invalid as exc:
        if mode == "swap":
            require(str(exc) == "affine mismatch", "weak swap")
        return mode
    raise ValueError("accepted edit " + c.key)


def verify(data):
    stats = Counter()
    for key, cases in groups().items():
        a, b = [image(data, key, arm) for arm in "AB"]
        left, before = checks(key, cases, a)
        right, after = checks(key, cases, b)
        for c, steps in zip(cases, decode(b["sierra"])):
            same = normalized(left[c.key], a) == normalized(right[c.key], b)
            require(same == (c.name not in PLAN), "unplanned change " + c.key)
            if same:
                stats["unchanged"] += 1
                continue
            stats["changed"] += 1
            for x, y in zip(before[c.key], after[c.key], strict=True):
                lo, hi = x[2].lo, x[2].hi
                require(lo <= y[2].lo <= y[2].hi <= hi, "interval growth")
                stats["narrower"] += int((lo, hi) != (y[2].lo, y[2].hi))
                stats["identity"] += 1
                stats["replaced"] += int(x[2].tree != y[2].tree)
            stats[challenge(c, steps)] += 1
    print(dict(stats))


if __name__ == "__main__":
    verify(read())
