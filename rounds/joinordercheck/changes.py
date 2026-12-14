"""Reject operand confusion at a guard or incoming jump, including equal-typed values."""

from collections import Counter
from itertools import product

from compiled_pair import image
from joins import METHODS, expected, require
from observations import bindings, replay
from pins import SUITE

# isort: split
from adverse import normalized


def mismatch(ty, name, raw, original, pc, word):
    words = raw["words"].copy()
    words[pc] = word
    edited = replay.bind(ty, dict(raw, words=words))[name]
    for row in product(range(3), repeat=3):
        want = replay.encode(expected(name, ty, row))
        require(replay.run(original, row)[0] == want, "unmodified observation")
        if replay.run(edited, row)[0] != want:
            return True
    return False


def attack(ty, name, raw, f, changed):
    code = [(pc, i) for pc, i in f.code.items() if f.pc <= pc < f.end]
    pc, i = next((pc, i) for pc, i in code if i.flags == 18473)
    require(i.dst != i.rhs, "identical source")
    word = raw["words"][pc] + (i.rhs - i.dst)
    if name not in {"identical", "oneweak"}:
        word += (i.dst - i.rhs) << 32
    require(
        mismatch(ty, name, raw, f, pc, word), "surviving reversal " + name + " " + ty
    )
    if not changed:
        return "control"
    # Equally typed FP parameters are distinct. Copy the wrong one
    # without corrupting any type, RC address or instruction framing.
    for pc, i in code:
        if i.flags != 18442 or i.rhs not in (-5, -4, -3):
            continue
        for other in (-5, -4, -3):
            if i.rhs == other:
                continue
            if mismatch(
                ty, name, raw, f, pc, raw["words"][pc] + ((other - i.rhs) << 32)
            ):
                return "copy"
    if name == "distinct":
        pc = next(pc for pc, i in code if i.flags == 18438 and i.imm == 8)
        require(mismatch(ty, name, raw, f, pc + 1, 7), "same distinct tag")
        return "tag"
    raise ValueError("surviving copy " + name + " " + ty)


def verify(data):
    stats = Counter()
    with bindings():
        for key in data["inputs"]:
            ty = key.split("_")[1]
            a, b = [image(data, k, key) for k in "AB"]
            before, after = [replay.bind(ty, p) for p in (a, b)]
            for name in METHODS:
                x, y = before[name], after[name]
                changed = normalized(a, x) != normalized(b, y)
                stats[attack(ty, name, b, y, changed)] += 1
    print(dict(stats))


if __name__ == "__main__":
    verify(SUITE.read())
