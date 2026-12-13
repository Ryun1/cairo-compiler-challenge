"""Independently certify source partitions, then break one immediate in every transformed entry."""

import copy
from collections import Counter

import signed_paths
import unsigned_paths
from accounts import groups
from dispatch import Invalid, bind, encode, run
from signed_paths import ENDS

from receipts import read, require


def structure(c, f):
    # The sums of lower bounds for a prefix and its actual complement
    # are taken separately. Do not subtract two overapproximations.
    target = []
    start = 0
    for end in ENDS[c.name]:
        xs = c.terms[start:end]
        same = xs[0][0]
        require(xs[-1][0] == same, "different check directions")
        require(c.name != "labels", "incompatible handlers")

        def bounds(term, same=same):
            raw = term[1:]
            lo, hi = (0, 255) if raw.isalpha() else (int(raw), int(raw))
            return (lo, hi) if term[0] == same else (-hi, -lo)

        ranges = list(map(bounds, xs))
        for j in range(len(xs) + 1):
            require(
                0 <= sum(lo for lo, _ in ranges[:j]), "unchecked opposite excursion"
            )
            require(0 <= sum(lo for lo, _ in ranges[j:]), "unchecked transient peak")
            require(sum(hi for _, hi in ranges[:j]) <= c.hi, "oversize subtotal")
        for term in xs[1:]:
            target.append("bounded_int_" + ("add" if term[0] == same else "sub"))
        target.append(
            c.ty
            + "_overflowing_"
            + ("add" if same == "+" else "sub")
            + ("_impl" if c.signed else "")
        )
        start = end
    require(start == len(c.terms), "incomplete plan")
    ops = [
        op.split("<")[0]
        for op in f.ops
        if "overflowing" in op or op.startswith("bounded_int_")
    ]
    require(ops == target, f"wrong operation sequence {c.key} {ops} {target}")


def normalized(f, p):
    # The common panic helper is the last seven words. Relative calls
    # into five-word constant stubs move as prior method lengths change.
    words = p["words"]
    result = words[f.pc : f.end]
    for pc, i in f.code.items():
        if f.pc <= pc < f.end and i.flags == 4356:
            target = pc + i.imm
            body = f.code[target]
            call = f.code[target + 2]
            require(
                body.flags == 18438
                and body.dst == 0
                and call.flags == 4356
                and target + 2 + call.imm == len(words) - 7
                and f.code[target + 4].flags == 8331,
                "unknown panic stub",
            )
            result[pc - f.pc + 1] = body.imm
    hints = {pc - f.pc: h for pc, h in f.hints.items() if f.pc <= pc < f.end}
    return result, hints, words[-7:]


def reject_hint(c, method):
    validate = (
        signed_paths.hints if c.signed else lambda c, m: unsigned_paths.hints(c, m, 0)
    )
    validate(c, method)
    pc = min(pos for pos in method.hints if method.pc <= pos < method.end)
    tag, test, (kind, n), dst = method.hints[pc]
    altered = copy.copy(method)
    altered.hints = method.hints.copy()
    altered.hints[pc] = tag, test, (kind, n - 1), dst
    try:
        validate(c, altered)
    except Invalid:
        return
    raise ValueError("wrong comparison accepted")


def edit(c, p, method, cases, key):
    amounts = {abs(int(t)) for t in c.terms if t[-1].isdigit()}
    pc = next(
        pos
        for pos, i in method.code.items()
        if method.pc <= pos < method.end
        and i.flags in (18438, 18468, 18470)
        and i.imm in amounts
    )
    words = p["words"].copy()
    require(0 < words[pc + 1] <= c.hi, "not a typed literal")
    words[pc + 1] -= 1
    altered = bind(key, dict(p, words=words), cases)[c.key]
    for row in c.inputs():
        answer, index = c.oracle(row)
        if index is None:
            want = encode(answer)
            require(run(method, row)[0] == want, "bad original")
            require(run(altered, row)[0] != want, "surviving edit")
            return
    raise ValueError("no normal answer")


def verify(d):
    stats = Counter()
    for key, cases in groups().items():
        old, new = [d["programs"][arm][key] for arm in "AB"]
        before, after = [bind(key, p, cases) for p in (old, new)]
        for c in cases:
            a, b = before[c.key], after[c.key]
            same = normalized(a, old) == normalized(b, new)
            require(same == (c.name not in ENDS), "unplanned change " + c.key)
            if same:
                stats["unchanged"] += 1
            else:
                structure(c, b)
                edit(c, new, b, cases, key)
                reject_hint(c, b)
                stats["detected"] += 1
    require(stats == {"detected": 80, "unchanged": 80}, "missing cases")
    print(dict(stats))


if __name__ == "__main__":
    verify(read())
