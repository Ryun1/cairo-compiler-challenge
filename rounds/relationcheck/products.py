"""Half-width products keep the last sum guard. Verify full and private entries."""

import re
from collections import Counter

from plan import require

# isort: split
from frames import Frame, oracle
from routing import Image
from stress_frames import inputs


class ProductImage(Image):
    def __init__(self, key, raw, candidate):
        self.optimized = candidate and key != "half_128"
        super().__init__(key, raw, raw["entries"], True)

    def operations(self, role, f):
        if not self.optimized:
            return super().operations(role, f)
        tokens = []
        for op in f.ops:
            name = op.split("<")[0]
            if name == "downcast":
                tokens.append("M")
            elif name.startswith("bounded_int_"):
                tokens.append({"add": "a", "sub": "s", "mul": "m"}[name[12:]])
            elif match := re.fullmatch(r"i\d+_overflowing_(add|sub)_impl", name):
                tokens.append("A" if match[1] == "add" else "S")
        plan = "MMSAAAMMSMMSA" if role == "terms" else "mmsaaammsmmsA"
        require("".join(tokens) == plan, "wrong product checks")
        require(
            len(f.hints) == 2 * sum(c.isupper() for c in plan), "wrong product hints"
        )
        # The earlier oracle spells out the two now absent operations.
        # Lowercase means evaluate with no RC cells, validating the result fits.
        self.mask[role] = plan[:-1] + "sa" + plan[-1]


def verify(key, raw_a, raw_b):
    a, b = ProductImage(key, raw_a, False), ProductImage(key, raw_b, True)
    require((raw_a == raw_b) == (a.width == 128), "unexpected product control")
    stats = Counter()
    samples = {}
    for role in ("apply", "terms"):
        labels = set()
        for i, x in enumerate(inputs(a.blocks[role].widths)):
            answers = []
            for image in (a, b):
                row = Frame(image, role, x)
                got = row.run()
                expected, bits, step = oracle(image, role, x)
                require(
                    got == expected and row.bits == bits, "product result, RC or hints"
                )
                answers.append((got, row, step))
            (old, first, start), (new, last, end) = answers
            require(
                old[:2] == new[:2] and start == end,
                "changed product output or failure position",
            )
            if i == 0:
                samples[role] = (
                    first.steps,
                    last.steps,
                    len(first.checks),
                    len(last.checks),
                )
            if i == 1 and role == "apply":
                require(
                    new[0] == int.from_bytes(f"i{a.width}_add Overflow".encode(), "big")
                    and end == len(a.mask["special"]),
                    "missing final panic",
                )
            stats["pairs"] += 1
            if new[0] is not None:
                stats["panic"] += 1
                labels.add(new[0])
        require(len(labels) == (1 if role == "apply" else 5), "unreached label")
    return stats, samples
