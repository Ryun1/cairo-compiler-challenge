"""Replay every paired program, including the unchanged wide helper."""

import argparse
import json
from collections import Counter

import play
import record_products
import symbolic
from series import Product, require

# isort: split
from frames import Frame, oracle
from products import ProductImage
from stress_frames import inputs


class Half(ProductImage):
    def __init__(self, key, raw, after):
        self.follow = after and key == "half_128"
        super().__init__(key, raw, True)

    def operations(self, role, f):
        if self.follow and role == "special":
            names = [s.split("<")[0] for s in f.ops]
            actual = [
                s for s in names if s.startswith(("bounded_int_", "i128_overflowing"))
            ]
            want = [
                "bounded_int_" + {"m": "mul", "s": "sub", "a": "add"}[x]
                for x in "mmsaaammsmmsmmsmmm"
            ]
            require(
                actual == want + ["i128_overflowing_add_impl"] and len(f.hints) == 2,
                "remaining product checks",
            )
            self.mask[role] = "mmsaaammsmmsmmsmammA"
        else:
            super().operations(role, f)


def half(key, left, right):
    a, b = Half(key, left, False), Half(key, right, True)
    require((a.raw != b.raw) == b.follow, "unexpected half-width change")
    for name, f in a.blocks.items():
        if name != "special":
            require(f.canonical() == b.blocks[name].canonical(), "relocated change")
    stats = Counter()
    sample = {}
    for role in ("apply", "terms"):
        for i, x in enumerate(inputs(a.blocks[role].widths)):
            pair = []
            for image in (a, b):
                frame = Frame(image, role, x)
                got = frame.run()
                want, bits, step = oracle(image, role, x)
                require(got == want and frame.bits == bits, "six-result frame or hints")
                pair.append((got, step, frame))
            (old, first, u), (new, last, v) = pair
            require(
                old[:2] == new[:2] and first == last, "output or first panic changed"
            )
            if i == 0:
                sample[role] = (u.steps, v.steps, len(old[2]), len(new[2]))
            if i == 1 and role == "apply":
                require(
                    new[0] == int.from_bytes(f"i{a.width}_add Overflow".encode(), "big")
                    and last == len(b.mask["special"]),
                    "final panic lost",
                )
            stats["pairs"] += 1
            if new[0] is not None:
                stats["panic"] += 1
    return stats, sample


def mutations(f):
    stats = Counter()
    row = (7, 5, -13, 17)
    want = play.oracle(f, row)[0]
    for pc, i in f.code.items():
        if i.flags != 18506:
            continue
        words = f.words.copy()
        words[pc] -= 32 << 48
        bad = Product(f.key, dict(f.raw, words=words), True)
        have = play.Frame(bad, row).run()
        if have[:3] != want[:3]:
            stats["output_edit"] += 1
        elif have[3] != want[3]:
            stats["check_edit"] += 1
        else:
            stats["silent_edit"] += 1
    require(
        stats["silent_edit"]
        == int(f.kind not in ("logged", "prefix")) + int(f.w < 128),
        "unexpected product influence",
    )
    return stats


def verify(data):
    record_products.verify(data)
    groups = {"changed": Counter(), "controls": Counter(), "half": Counter()}
    rows = []
    for key in sorted(data["inputs"]):
        left, right = (data["programs"][arm][key] for arm in "AB")
        if key.startswith("half_"):
            counts, sample = half(key, left, right)
            kind = "half"
        else:
            a, b = Product(key, left, False), Product(key, right, True)
            require((a.raw != b.raw) == b.changed, "control drift")
            counts, sample = play.verify(a, b)
            rows.append((key, a, b))
            if b.changed:
                counts.update(mutations(b))
            kind = "changed" if b.changed else "controls"
        counts["words_A"] += len(left["words"])
        counts["words_B"] += len(right["words"])
        counts["images"] += 1
        groups[kind].update(counts)
        print(key, (len(left["words"]), len(right["words"])), sample, flush=True)
    for key, counts in groups.items():
        print(key, dict(sorted(counts.items())), flush=True)
    for width in (16, 32, 64, 128):
        print(
            width,
            "symbolic paths",
            symbolic.check(r for r in rows if r[1].w == width),
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    d = json.loads(record_products.IMAGE.read_text())
    verify(d)
    if parser.parse_args().rebuild:
        fresh = record_products.build()
        for k in ("inputs", "deps", "programs", "samples", "revisions", "scripts"):
            require(d[k] == fresh[k], "rebuild mismatch " + k)
