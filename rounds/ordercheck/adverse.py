"""Ensure old guards survive where needed and altered operands are detected semantically."""

from collections import Counter

from capture_order import PAIRS, read, require
from cases_order import expected, methods
from paths_order import PLANS
from replay_order import bind, encode, run


def normalized(raw, f):
    body = raw["words"][f.pc : f.end]
    # Relative destinations can change as neighbouring methods shrink.
    # Replace a call offset by the constant passed to the same panic
    # helper only after checking the complete five-word stub.
    shared = len(raw["words"]) - 7
    for pc, i in f.code.items():
        if not f.pc <= pc < f.end or i.flags != 4356:
            continue
        target = pc + i.imm
        lit = f.code[target]
        call = f.code[target + 2]
        require(
            (lit.flags, lit.dst, lit.lhs, lit.rhs) == (18438, 0, -1, 1)
            and (call.flags, call.dst, call.lhs, call.rhs) == (4356, 0, 1, 1)
            and target + 2 + call.imm == shared
            and f.code[target + 4].flags == 8331,
            "unknown helper shape",
        )
        body[pc - f.pc + 1] = lit.imm
    hints = {pc - f.pc: h for pc, h in f.hints.items() if f.pc <= pc < f.end}
    return body, hints, raw["words"][-7:]


def alter(raw, ty, name, f):
    words = raw["words"].copy()
    ops = [(pc, i) for pc, i in f.code.items() if f.pc <= pc < f.end]
    if name == "plus":
        # Corrupt the tag on a non-wrapped result.
        pc = next(pos for pos, i in ops if i.flags == 18438 and i.imm == 2)
        words[pc + 1] = 3
    elif name == "weakonly":
        pc, i = next((p, i) for p, i in ops if i.flags == 4356)
        dest = pc + i.imm + 1
        require(words[dest] == int.from_bytes(b"not_strict", "big"), "label")
        words[dest] += 1
    else:
        pc, i = next((pos, i) for pos, i in ops if i.flags == 18473)
        require(i.dst != i.rhs, "same input")
        # Replace x-y with y-x, or with y-y for an equality test.
        words[pc] += i.rhs - i.dst
        if name not in ("alias", "alias2"):
            words[pc] += (i.dst - i.rhs) << 32
    edited = bind(ty, dict(raw, words=words))[name]
    for row in ((0, 0, 0), (1, 2, 3), (2, 1, 3), (1, 0, 1), (1, 1, 2), (3, 2, 1)):
        want = encode(expected(name, ty, row))
        require(run(f, row)[0] == want, "bad original")
        if run(edited, row)[0] != want:
            return
    raise ValueError("surviving edit " + name + " " + ty)


def verify():
    for key in PAIRS:
        d = read(key)
        stats = Counter()
        for module in d["inputs"]:
            ty = module.split("_")[1]
            old, new = (d["programs"][a][module] for a in "AB")
            x, y = bind(ty, old), bind(ty, new)
            for name in methods(ty):
                a, b = x[name], y[name]
                require(a.abi == b.abi and a.has_rc == b.has_rc, "ABI")
                same = normalized(old, a) == normalized(new, b)
                require(same == (name not in PLANS), "wrong plan " + name + " " + ty)
                if same:
                    stats["controls"] += 1
                if not same or name == "weakonly":
                    alter(new, ty, name, b)
                    stats["detected"] += 1
        require(stats == {"controls": 60, "detected": 130}, "coverage")
        print(key, dict(stats))


if __name__ == "__main__":
    verify()
