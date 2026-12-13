"""Replay controls, exact boundaries and malformed witnesses."""

import itertools
import random
from collections import Counter

from wide_vm import (
    MUL,
    H,
    Invalid,
    K,
    P,
    Program,
    Wide,
    bounds,
    model,
    require,
    validate,
)


def values(ex):
    intervals = [bounds(t) for t in ex.inputs]
    grids = [
        sorted({lo, hi, lo + 1, hi - 1, max(-1, lo), 0, 1}) for lo, hi in intervals
    ]
    if ex.kind == "nested":
        grids[-1] = sorted(set(grids[-1]) | {-2, 2})
    if ex.inputs == ("i128", "i128"):
        # Cross the sign limit, the high-limb transition, and the field
        # modulus. Include exact neighboring residues, signed zero and carries.
        points = {0}
        for v in (1, 2, 3, K - 1, K, K + 1, (H + 1) // 3, H // 2, H - 2, H - 1):
            points.update((v, -v))
        points.add(-H)
        grids = [sorted(points)] * 2
    yield from itertools.product(*grids)
    rng = random.Random(0xCA120)
    for _ in range(25):
        yield tuple(rng.randint(lo, hi) for lo, hi in intervals)


def replay(p, params, flags, sample, stats):
    raw = params + flags
    want, bits = model(p, params, flags)
    vm = Wide(p, raw)
    require(vm.run() == want and vm.bits == bits, "hint, ABI or RC")
    require(tuple(vm.decisions) == flags, "selector choice")
    if sample and p.hints:
        require(Wide(p, raw, P - 1).run() == want, "nonbinary truth")
        stats["nonbinary"] += 1
        for j, (_, kind) in enumerate(vm.witnesses):
            if kind == "AllocSegment":
                continue
            changes = {
                "DivMod": ("x", "y", "compensate"),
                "WideMul128": ("upper", "lower", "compensate"),
            }.get(kind, ("flip",))
            for edit in changes:
                try:
                    Wide(p, raw, P - 1, (j, edit)).run()
                except Invalid as err:
                    require(
                        str(err) in ("failed RC", "inconsistent memory"),
                        "unrelated rejection",
                    )
                    stats["bad_" + kind] += 1
                else:
                    raise ValueError("malformed hint accepted")
    return want, vm


def compare(a, b):
    ex = a.ex
    stats = Counter()
    seen = set()
    messages = set()
    for flags in ex.paths():
        stats["paths"] += 1
        for i, x in enumerate(values(ex)):
            sample = i < 3 or i % (79 if len(x) > 2 else 29) == 0
            old, va = replay(a, x, flags, sample, stats)
            new, vb = replay(b, x, flags, sample, stats)
            require(old[:2] == new[:2], "observable changed")
            stats["pairs"] += 1
            stats["negative_cells"] += sum(v > P // 2 for v in new[1])
            stats["ok" if new[0] is None else "panic"] += 1
            if new[0] is not None:
                messages.add(new[0])
            stats["rc_before"] += len(old[2])
            stats["rc_after"] += len(new[2])
            stats["steps_before"] += va.steps
            stats["steps_after"] += vb.steps
            seen.update(vb.visited)
    if ex.control:
        require(messages == {MUL}, "unsafe control")
    elif b.mode == "":
        require(not messages and set(b.code) == seen, "pure path uncovered")
    elif ex.kind == "escape":
        require(len(messages) == 2, "retained sum edges")
    elif ex.kind in ("mixed", "nested"):
        require(MUL in messages and len(messages) > 1, "checked suffix coverage")
    elif ex.kind == "dot":
        require(len(messages) == 1, "retained sum overflow")
    stats["visited"] += len(seen)
    stats["instructions"] += len(b.code)
    return stats


def changes(p):
    # Replace each caller-side scalar multiplication by a legal addition
    # without changing its inputs. The retained helper is checked separately.
    start = validate(p, {})
    args = (3, 5, 7, 11)[: len(p.ex.inputs)]
    flags = (1,) * p.ex.flags
    expected, _ = model(p, args, flags)
    count = 0
    for pc, i in p.code.items():
        if pc < start and i.flags in (18506, 18504, 18502, 18500):
            words = p.words.copy()
            words[pc] -= 32 << 48
            bad = Program(dict(p.raw, words=words), p.ex, p.candidate)
            require(
                Wide(bad, args + flags).run()[:2] != expected[:2], "lost term survived"
            )
            count += 1
    require(count == p.ex.modes[0].count("m") - p.mode.count("m"), "product count")
    return count


def boundaries(p):
    start = validate(p, {})

    def edit(offset, old, new):
        words = p.words.copy()
        require(words[start + offset] == old, "magnitude layout")
        words[start + offset] = new
        return Program(dict(p.raw, words=words), p.ex, p.candidate)

    # At all four sign-specific edges a one-unit relaxation admits
    # the opposite result. Failures and successes are both observable.
    for args, offset, constant in [
        ((-H, -1), 90, H),
        ((H - 1, 1), 85, H),
        ((-H, 1), 109, H + 1),
        (((H + 1) // 3, -3), 114, H - 1),
    ]:
        expected, _ = model(p, args, ())
        fault = (6, "flip")
        try:
            Wide(p, args, fault=fault).run()
        except Invalid as err:
            require(str(err) == "failed RC", "unrelated failure")
        else:
            raise ValueError("invalid edge admitted")
        bad = Wide(edit(offset, constant, constant - 1), args, fault=fault).run()
        require(
            (bad[0] is None) != (expected[0] is None), "missing endpoint counterexample"
        )
    require(Wide(p, (K, K)).run()[0] == MUL, "high limb did not reject")
    require(
        Wide(edit(79, 53, 2), (K, K)).run()[:2] == (None, (0,)),
        "lost high limb not observed",
    )
    return 5
