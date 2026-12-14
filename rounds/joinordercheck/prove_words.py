"""Derive assembly obligations from complete source-equivalent branch trees."""

from collections import Counter

from compiled_pair import image
from joins import HERE, require
from observations import bindings, replay
from pins import SUITE
from source_proofs import recovered

# isort: split
from paths_order import (
    FILES,
    W,
    array,
    cell,
    check_lines,
    failure,
    leaves,
    operand,
    templates,
)


def machine():
    sources = [(HERE.parent / path).read_text() for path in FILES]
    # Directly load the single log cell or hand the signed subtraction
    # suffix to its existing signed model after the initial comparison.
    mark = "    if w = instr 2566 d (-1) 1 then"
    require(sources[-1].count(mark) == 1, "interpreter drift")
    sources[-1] = sources[-1].replace(
        mark,
        """    if w = instr 18432 0 a 0 then
      guard (ahead.isNone)
      let .arr 0 ← ap s a | none
      let some x := s.log | none
      step (pc+1) (put s x) none events
    else if w = instr 2566 0 (-1) 1 ∧ !s.bits.isEmpty then
      guard (events.isEmpty && ahead.isNone)
      Resolve.run words width logSite payload (fuel+1) pc s
    else if w = instr 2566 d (-1) 1 then""",
    )
    return sources + [
        "open Checked.Signed Resolve Resolve.Cell Compare",
        "set_option maxRecDepth 32768",
        "set_option maxHeartbeats 18000000",
    ]


def signed_sites(f, n):
    # First hint branches on the ordering, next two on signed arithmetic.
    hints = [(pc - f.pc, h) for pc, h in sorted(f.hints.items()) if f.pc <= pc < f.end]
    (initial, cmp), (first, ok), (second, high) = hints
    dst = ("cell", "AP", 0)
    require(
        cmp == ("TestLessThan", ("read", dst), ("imm", n), ("cell", "AP", -1)),
        "wrong ordering",
    )
    require(
        ok
        == (
            "TestLessThan",
            ("sum", ("read", ("cell", "AP", -1)), ("imm", n // 2)),
            ("imm", n),
            dst,
        ),
        "wrong success probe",
    )
    require(
        second == first + 2
        and high == ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst),
        "wrong direction",
    )
    return initial, first, second


def goal(name, f, raw, n, events, leaf, direction=None):
    words = raw["words"]
    external = any(f.pc <= pc < f.end and i.flags == 4356 for pc, i in f.code.items())
    # These interpreters only accept forward relative branches/calls.
    body = words[f.pc : None if external else f.end]
    payload = len(body) - 7 if external else len(body)
    probes = []
    bits = []
    tests = []
    checks = []
    frame = []
    logged = "none"
    for op, bit in events:
        cmp = op[1] == "-"
        tests.append(f"({str(cmp).lower()},{operand(op, n)},{str(bit).lower()})")
        if cmp:
            checks.append("lin " + operand(op, n, 0 if bit else W))
    if direction is None:
        sites, log = templates(f, n, "post" if name == "logged" else name)
        if name == "logged":
            require(events[0][0] == "a-b", "different log branch")
            logged = "some (" + cell("c" if events[0][1] else "a", n) + ")"
    else:
        initial, ok, high = signed_sites(f, n)
        sites, log = [(initial, True)], None
        diff = "a-b" if events[0][1] else "b-a"
        probes.append(f"({ok},false,{operand(diff, n)})")
        h = n // 2
        if direction == "success":
            bits = ["true"]
            checks.append("lin " + operand(diff, n, h))
            if n < W:
                checks.append("lin " + operand(diff, n, W - h))
        else:
            probes.append(f"({high},true,{operand(diff, n)})")
            bits = ["false", str(direction == "Overflow").lower()]
            checks.append(
                "lin " + operand(diff, n, -h if direction == "Overflow" else W + h)
            )
    if log is None:
        log = len(body)
    fp = [cell(s, n) for s in "cba"]
    if f.has_rc:
        fp.append("rc 0")
        frame.append("rc " + str(len(checks)))
    else:
        require(not checks, "missing builtin")
    if failure(leaf):
        require(f.tagged, "untagged fault")
        frame += ["num 1", "msg 0", "msg 1"]
        error = f'some (num (label "{leaf}"))'
    else:
        error = "none"
        vals = leaf if isinstance(leaf, tuple) else (leaf,)
        require(len(vals) == len(f.result), "result shape")
        if f.tagged:
            frame += ["num 0"] * (3 - len(vals))
        frame.extend(cell(x, n) for x in vals)
    site_list = array([f"({pc},{str(pending).lower()})" for pc, pending in sites])
    state = f"({{fp:={array(fp)},bits:={array(bits)}}} : State Form)"
    want = f"some ⟨{array(frame)},{array(checks)},{array(probes)},{logged},{error}⟩"
    return (
        tuple(body),
        f"{len(frame)} {log} {payload} {site_list} 180 0 {state} none {array(tests)}={want}",
    )


def distances(d):
    with bindings():
        for key in d["inputs"]:
            ty = key.split("_")[1]
            n = 1 << int(ty[1:])
            raw = image(d, "B", key)
            fs = replay.bind(ty, raw)
            for name in ("gap", "guarded"):
                f = fs[name]
                for high in (True, False):
                    diff = "a-b" if high else "b-a"
                    order = (("a-b", high),)
                    if ty.startswith("u"):
                        for ok in (True, False):
                            payload = (diff,) if ok else ty + "_sub Overflow"
                            yield (
                                name,
                                ty,
                                goal(name, f, raw, n, order + ((diff, ok),), payload),
                            )
                    else:
                        for tag in ("success", "Overflow", "Underflow"):
                            payload = (
                                (diff,) if tag == "success" else ty + "_sub " + tag
                            )
                            yield name, ty, goal(name, f, raw, n, order, payload, tag)


def cases(d):
    for ty, name, f, raw, plan in recovered(d):
        for events, leaf in leaves(plan):
            yield name, ty, goal(name, f, raw, 1 << int(ty[1:]), events, leaf)
    yield from distances(d)


def batch(rows):
    lines = machine()
    names = {
        "Resolve.branch",
        "Compare.equality",
        "Resolve.exactAdd",
        "Resolve.exactSub",
        "MixedWord.exact",
        "MixedWord.honest",
    }
    for i, (body, claims) in enumerate(rows.items()):
        lines.append(f"def image_{i} : Words := {list(body)}")
        for claim, label in claims.items():
            require(label not in names, "duplicate claim")
            lines += [
                f"theorem {label} : walk image_{i} {claim} := by decide +kernel",
                f"#print axioms {label}",
            ]
            names.add(label)
    check_lines("\n".join(lines) + "\n", names)


def prove(d):
    counts = Counter()
    unique = {}
    for name, ty, (body, goal) in cases(d):
        i = counts[name, ty]
        counts[name, ty] += 1
        unique.setdefault(body, {}).setdefault(goal, f"word_{name}_{ty}_{i}")
    print(
        "paths",
        sum(counts.values()),
        "unique",
        sum(len(group) for group in unique.values()),
        flush=True,
    )
    todo = {}
    weight = 0
    for body, group in unique.items():
        cost = len(body) + len(group) * 110
        if todo and weight + cost > 4200:
            batch(todo)
            print("through", list(list(todo.values())[-1].values())[-1], flush=True)
            todo = {}
            weight = 0
        todo[body] = group
        weight += cost
    if todo:
        batch(todo)
    print("complete", len(counts), "method proofs", flush=True)


if __name__ == "__main__":
    prove(SUITE.read())
