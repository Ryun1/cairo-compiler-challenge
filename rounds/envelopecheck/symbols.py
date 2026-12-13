"""Compile symbolic path obligations against the assembled instruction words."""

from sections import W, require
from updates import HERE

# isort: split
from plan import label
from proofs import check_lines
from trace_lean import array

BASE = (
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
)


def form(u, end, bias=0):
    terms = u.terms[:end]
    sign = -1 if u.sub else 1
    offset = sign * sum(x for x in terms if type(x) is int)
    return f"⟨1,{sign * terms.count('x')},{sign * terms.count('y')},{offset + bias}⟩"


def states(f):
    yield None, False
    if f.zeros:
        yield "direct", False
    for stop in f.tests:
        yield stop, False
        yield stop, True


def receipt(f, stop, high):
    u = f.u
    h = u.h
    flags = []
    probes = []
    checks = []
    guards = []
    failure = None

    for j, end in enumerate(f.tests):
        value = form(u, end)
        probes.append(f"({f.sites[2 * j]},false,{value})")
        if end == stop:
            probes.append(f"({f.sites[2 * j + 1]},true,{value})")
            flags.extend(["false", str(high).lower()])
            checks.append("lin " + form(u, end, -h if high else W + h))
            failure = label(u.w, u.op, high)
            break
        flags.append("true")
        checks.append("lin " + form(u, end, h))
        if u.w < 128:
            checks.append("lin " + form(u, end, W - h))
        if (u.kind == "pause" and end == 1) or (u.kind == "fixed" and end == 2):
            edge = 0 if u.kind == "pause" else -h if u.sub else h - 1
            guards.append(
                f"({f.zeros[0]},{form(u, end, -edge)},{str(stop != 'direct').lower()})"
            )
            if stop == "direct":
                failure = "freeze" if u.kind == "pause" else label(u.w, u.op, not u.sub)
                break
    frame = [f"rc {len(checks)}"]
    if failure is not None:
        frame += ["num 1", "msg 0", "msg 1"]
        error = f'some (num (label "{failure}"))'
    else:
        frame += [
            "num 0",
            "lin " + form(u, 1) if f.pair else "num 0",
            "lin " + form(u, len(u.terms)),
        ]
        error = "none"
    fp = ["lin ⟨1,0,0,0⟩", "lin ⟨0,1,0,0⟩", "lin ⟨0,0,1,0⟩"][: 1 + len(u.slots)]
    fp = fp[::-1] + ["rc 0"]
    state = f"({{fp:={array(fp)},bits:={array(flags)},guards:={array(guards)}}} : State Form)"
    want = f"some ⟨{array(frame)},{array(checks)},{array(probes)},none,{error}⟩"
    return state, want


def prove(rows, selection=None):
    lines = [(HERE.parent / p).read_text() for p in BASE] + [
        "open Checked.Signed Resolve Resolve.Cell",
        "set_option maxRecDepth 16384",
        "set_option maxHeartbeats 6000000",
    ]
    names = {
        "Resolve.branch",
        "Resolve.exactScale",
        "Resolve.exactAdd",
        "Resolve.exactSub",
        "Checked.Signed.flags",
    }
    count = 0
    for name, f in rows:
        lines.append(f"def words_{name} : Words := {f.words}")
        for j, (stop, high) in enumerate(states(f)):
            if selection is not None and j not in selection:
                continue
            state, want = receipt(f, stop, high)
            fuel = 300 if len(f.tests) > 8 else 100
            expr = f"run words_{name} 4 {len(f.words)} {f.payload} {fuel} 0 {state}"
            theorem = f"trace_{name}_{j}"
            lines.extend(
                [
                    f"theorem {theorem} : {expr}={want} := by decide +kernel",
                    f"#print axioms {theorem}",
                ]
            )
            names.add(theorem)
            count += 1
    check_lines("\n".join(lines) + "\n", names)
    require(count > 0, "empty obligation set")
    return count
