"""Source partitions and concrete machine-state obligations for every changed method."""

from collections import Counter
from dataclasses import dataclass

from capture_order import HERE, PAIRS, read, require
from replay_order import bind

# isort: split
from proofs import check_lines
from trace_lean import array

W = 1 << 128
FILES = (
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "crestcheck/Unsigned.lean",
    "ordercheck/Compare.lean",
)


@dataclass(frozen=True)
class Guard:
    condition: str
    yes: object
    no: object


# A subtraction branches on a nonnegative difference. Equality code
# branches on *inequality*. An addition branches on no carry.
PLANS = {
    "window": Guard("a-b", "open", Guard("c-b", 4, "close")),
    "weak": Guard("b-a", Guard("c-b", Guard("c=a", 5, 4), 2), 1),
    "strict": Guard("b-a", Guard("b-c", 2, 4), 1),
    "reverse": Guard("a-b", Guard("b-c", 4, 2), 1),
    "ties": Guard("a-b", Guard("b-a", "c", 2), 1),
    "alias": Guard("a=b", 1, Guard("b-c", 2, 4)),
    "alias2": Guard("b=a", 1, Guard("c=b", 2, 4)),
    "post": Guard("a-b", "logged", Guard("c-b", "a", "denied")),
    "same": Guard("a-b", "c", "b"),
    "fork": Guard("a-b", Guard("b-c", 3, 1), Guard("b-c", 4, 6)),
    "plus": Guard("a+b", ("a+b", 2), ("a+b-n", 1)),
    "minus": Guard("a-b", ("a-b", 2), ("a-b+n", 1)),
    "carry": Guard("a+b", Guard("a-c", 6, 4), Guard("c-a", 3, 1)),
    "borrow": Guard("a-b", Guard("c-a", 6, 4), Guard("a-c", 3, 1)),
}


def leaves(plan, events=()):
    if isinstance(plan, Guard):
        for flag, path in ((True, plan.yes), (False, plan.no)):
            yield from leaves(path, (*events, (plan.condition, flag)))
    else:
        yield events, plan


def failure(leaf):
    return isinstance(leaf, str) and leaf not in ("a", "b", "c")


def operand(s, n, extra=0):
    x, y, z = (int(s[0] == k) for k in "abc")
    if len(s) > 1:
        sign = 1 if s[1] == "+" else -1
        x += sign * int(s[2] == "a")
        y += sign * int(s[2] == "b")
        z += sign * int(s[2] == "c")
    shift = {"": 0, "-n": -n, "+n": n}[s[3:]]
    return f"⟨{x},{y},{z},{shift + extra}⟩"


def cell(s, n):
    return f"num {s}" if isinstance(s, int) else "lin " + operand(s, n)


def templates(f, n, method):
    sites = []
    log = None
    for pc, h in sorted(f.hints.items()):
        if not f.pc <= pc < f.end:
            continue
        if h[0] == "AllocSegment":
            require(
                h == ("AllocSegment", ("cell", "AP", 0)) and log is None, "wrong log"
            )
            log = pc - f.pc
            continue
        pending = h == (
            "TestLessThan",
            ("read", ("cell", "AP", 0)),
            ("imm", n),
            ("cell", "AP", -1),
        )
        require(
            pending
            or h
            == (
                "TestLessThan",
                ("sum", ("read", ("cell", "FP", -5)), ("read", ("cell", "FP", -4))),
                ("imm", n),
                ("cell", "AP", 0),
            ),
            "wrong operand or threshold",
        )
        sites.append((pc - f.pc, pending))
    require((log is not None) == (method == "post"), "wrong effect count")
    require(
        [pc for pc, _ in sites]
        == sorted(
            pc - f.pc
            for pc, i in f.code.items()
            if f.pc <= pc < f.end and i.flags == 2566
        ),
        "wrong branch coverage",
    )
    return sites, log


def obligation(name, f, words, n, events, leaf):
    sites, log = templates(f, n, name)
    external = any(f.pc <= pc < f.end and i.flags == 4356 for pc, i in f.code.items())
    # The model accepts only forward relative jumps/calls. Retain the
    # complete suffix whenever the method calls a shared panic helper.
    body = words[f.pc : None if external else f.end]
    payload = len(body) - 7 if external else len(body)
    if log is None:
        log = len(body)
    frame = []
    tests = []
    checks = []
    for s, flag in events:
        cmp = s[1] != "="
        tests.append(f"({str(cmp).lower()},{operand(s, n)},{str(flag).lower()})")
        if cmp:
            bias = (W - n if flag else -n) if s[1] == "+" else (0 if flag else W)
            checks.append("lin " + operand(s, n, bias))
    fp = [cell(v, n) for v in "cba"]
    if f.has_rc:
        fp.append("rc 0")
        frame.append("rc " + str(len(checks)))
    else:
        require(not checks, "untyped range checks")
    if failure(leaf):
        require(f.tagged, "untagged failure")
        frame += ["num 1", "msg 0", "msg 1"]
        err = f'some (num (label "{leaf}"))'
    else:
        err = "none"
        values = leaf if isinstance(leaf, tuple) else (leaf,)
        require(len(values) == len(f.result), "wrong leaf")
        if f.tagged:
            frame += ["num 0"] * (1 + 2 - len(values))
        frame.extend(cell(x, n) for x in values)
    logged = (
        "some (" + cell("a", n) + ")"
        if name == "post" and not failure(leaf)
        else "none"
    )
    state = f"({{fp:={array(fp)},bits:=[]}} : State Form)"
    expected = f"some ⟨{array(frame)},{array(checks)},[],{logged},{err}⟩"
    site_list = array([f"({pc},{str(pending).lower()})" for pc, pending in sites])
    expr = f"{len(frame)} {log} {payload} {site_list} 120 0 {state} none {array(tests)}={expected}"
    return tuple(body), expr


def methods(ty, raw):
    for name, f in bind(ty, raw).items():
        if name not in PLANS:
            continue
        for j, (path, leaf) in enumerate(leaves(PLANS[name])):
            body, expr = obligation(name, f, raw["words"], 1 << int(ty[1:]), path, leaf)
            yield name + "_" + ty + "_" + str(j), body, expr


def prove(group):
    lines = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell Compare",
        "set_option maxRecDepth 12288",
        "set_option maxHeartbeats 8000000",
    ]
    names = {
        "MixedWord.exact",
        "MixedWord.honest",
        "Compare.equality",
        "Resolve.exactAdd",
        "Resolve.exactSub",
    }
    count = 0
    for w, rows in enumerate(group.items()):
        body, obligations = rows
        lines.append(f"def image_{w} : Words := {list(body)}")
        for expr, name in obligations.items():
            thm = "gate_" + name
            lines.append(f"theorem {thm} : walk image_{w} {expr} := by decide +kernel")
            lines.append(f"#print axioms {thm}")
            names.add(thm)
            count += 1
    check_lines("\n".join(lines) + "\n", names)
    print(count, "unique reductions", flush=True)
    return count


def groups():
    arms = [read(name)["programs"]["B"] for name in PAIRS]
    by_body = {}
    entries = Counter()
    for k, p in arms[0].items():
        q = arms[1][k]
        require(
            all(p[a] == q[a] for a in ("words", "casm", "hints")),
            "different candidate code",
        )
        ty = k.split("_")[1]
        left = list(methods(ty, p))
        require(left == list(methods(ty, q)), "different obligations")
        for name, body, expr in left:
            by_body.setdefault(body, {}).setdefault(expr, name)
            entries[k] += 1
    print("candidate paths", dict(entries), sum(entries.values()), flush=True)
    return by_body


if __name__ == "__main__":
    batch = {}
    budget = count = 0
    for body, rows in groups().items():
        weight = len(body) + len(rows) * 70
        if budget + weight > 3600 and batch:
            count += prove(batch)
            batch = {}
            budget = 0
        batch[body] = rows
        budget += weight
    if batch:
        count += prove(batch)
    print("total reductions", count)
