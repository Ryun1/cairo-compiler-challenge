"""Replay signed methods and all reachable helpers without rewriting relative addresses."""

from accounts import groups
from dispatch import bind

from receipts import HERE, read, require

# isort: split
from proofs import check_lines
from trace_lean import array

W = 1 << 128
BASE = (
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
)
ENDS = {
    "credit": [3],
    "debit": [3],
    "same": [3],
    "fits": [3],
    "repeat": [7],
    "moving": [5],
    "split": [1, 2, 5],
    "dual": [3, 6],
    "window31": [31],
    "window32": [31, 32],
    "window33": [31, 32, 33],
    "window65": [31, 32, 63, 64, 65],
}


def form(c, end, bias=0):
    xs = c.terms[:end]
    a, b = [xs.count("+" + s) - xs.count("-" + s) for s in ("a", "b")]
    total = bias + sum(int(token) for token in xs if token[-1].isdigit())
    return f"⟨1,{a},{b},{total}⟩"


def hints(c, f):
    cells = {pc: x for pc, x in f.hints.items() if f.pc <= pc < f.end}
    sites = sorted(cells)
    require(len(sites) == 2 * len(ENDS[c.name]), "test count")
    h = 1 << (c.width - 1)
    dst = ("cell", "AP", 0)
    for ok, high in zip(sites[::2], sites[1::2], strict=True):
        require(
            high == ok + 2
            and cells[ok]
            == (
                "TestLessThan",
                ("sum", ("read", ("cell", "AP", -1)), ("imm", h)),
                ("imm", 2 * h),
                dst,
            )
            and cells[high]
            == ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst),
            "wrong test",
        )
    return sites


def expected(c, sites, stop, high):
    tests = ENDS[c.name]
    h = 1 << (c.width - 1)
    flags = []
    checks = []
    probes = []
    failure = None
    for j, end in enumerate(tests):
        value = form(c, end)
        probes.append(f"({sites[2 * j]},false,{value})")
        if end == stop:
            probes.append(f"({sites[2 * j + 1]},true,{value})")
            flags.extend(["false", str(high).lower()])
            checks.append("lin " + form(c, end, -h if high else W + h))
            op = "add" if c.terms[end - 1][0] == "+" else "sub"
            failure = (
                "first"
                if c.name == "same"
                else f"{c.ty}_{op} " + ("Overflow" if high else "Underflow")
            )
            break
        flags.append("true")
        checks.append("lin " + form(c, end, h))
        if c.width < 128:
            checks.append("lin " + form(c, end, W - h))
    frame = [f"rc {len(checks)}"]
    if failure is not None:
        frame += ["num 1", "msg 0", "msg 1"]
        error = f'some (num (label "{failure}"))'
    else:
        frame += ["num 0", "num 0", "lin " + form(c, len(c.terms))]
        error = "none"
    fp = ["lin ⟨1,0,0,0⟩", "lin ⟨0,1,0,0⟩", "lin ⟨0,0,1,0⟩"][: 1 + len(c.slots)]
    state = f"({{fp:={array(fp[::-1] + ['rc 0'])},bits:={array(flags)}}} : State Form)"
    want = f"some ⟨{array(frame)},{array(checks)},{array(probes)},none,{error}⟩"
    return state, want


def prove(key, raw, chosen=None):
    cases = groups()[key]
    fs = bind(key, raw, cases)
    # All jumps and calls accepted by Resolve.run are relative and forward.
    # Remove the unused prefix and keep the entire suffix, including every
    # called helper. No instruction word or relative address is edited.
    selected = [c for c in cases if c.name in ENDS and (not chosen or c.name in chosen)]
    base = min(fs[c.key].pc for c in selected)
    words = raw["words"][base:]
    payload = len(words) - 7
    lines = [(HERE.parent / p).read_text() for p in BASE] + [
        "open Checked.Signed Resolve Resolve.Cell",
        "set_option maxRecDepth 32768",
        "set_option maxHeartbeats 24000000",
        f"def image : Words := {words}",
    ]
    names = {
        "Resolve.branch",
        "Resolve.exactAdd",
        "Resolve.exactSub",
        "Checked.Signed.flags",
    }
    count = 0
    for c in selected:
        f = fs[c.key]
        require(
            c.signed and f.hints[base + payload] == ("AllocSegment", ("cell", "AP", 0)),
            "wrong panic helper",
        )
        sites = [pc - base for pc in hints(c, f)]
        states = [(None, False)] + [(k, h) for k in ENDS[c.name] for h in (False, True)]
        for j, (stop, high) in enumerate(states):
            state, want = expected(c, sites, stop, high)
            thm = f"run_{c.key}_{j}"
            lines.append(
                f"theorem {thm} : run image 4 {len(words)} {payload} 300 {f.pc - base} {state}={want} := by decide +kernel"
            )
            lines.append(f"#print axioms {thm}")
            names.add(thm)
            count += 1
    check_lines("\n".join(lines) + "\n", names)
    print(key, count, "symbolic paths", flush=True)
    return count


if __name__ == "__main__":
    d = read()
    for key, raw in d["programs"]["B"].items():
        if "_i" in key:
            batches = [
                ("credit", "debit"),
                ("split", "dual"),
                ("repeat", "moving", "fits"),
                ("same",),
            ]
            if key in ("billing_i16", "billing_i128"):
                batches += [("window31", "window32"), ("window33",), ("window65",)]
            count = sum(prove(key, raw, b) for b in batches)
            expected_count = sum(
                1 + 2 * len(ENDS[c.name]) for c in groups()[key] if c.name in ENDS
            )
            require(count == expected_count, "incomplete paths")
