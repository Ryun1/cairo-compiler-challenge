"""Kernel replay of the unsigned schedules, including AP+1 assignments and small-width biases."""

from accounts import groups
from dispatch import bind
from signed_paths import BASE, ENDS, W, form

from receipts import HERE, read, require

# isort: split
from proofs import check_lines
from trace_lean import array


def hints(c, f, base):
    cells = {pc: x for pc, x in f.hints.items() if f.pc <= pc < f.end}
    sites = []
    require(len(cells) == len(ENDS[c.name]), "wrong test count")
    limit = 1 << c.width
    for end, pc in zip(ENDS[c.name], sorted(cells), strict=True):
        name, lhs, rhs, dst = cells[pc]
        require(name == "TestLessThan" and rhs == ("imm", limit), "wrong threshold")
        delayed = c.terms[end - 1][0] == "-" or c.width == 128
        if delayed:
            require(
                lhs == ("read", ("cell", "AP", 0)) and dst == ("cell", "AP", -1),
                "wrong pending operand",
            )
            site = "none"
        else:
            op, left, right = lhs
            read, src = left
            kind, reg, offset = src
            require(
                op == "sum"
                and read == "read"
                and kind == "cell"
                and reg in ("AP", "FP")
                and right == ("read", ("cell", "AP", -1))
                and dst == ("cell", "AP", 0),
                "wrong sum operand",
            )
            site = f"some ({str(reg == 'FP').lower()},{offset})"
        sites.append((pc - base, site))
    return sites


def expected(c, sites, stop):
    limit = 1 << c.width
    flags = []
    checks = []
    probes = []
    failure = None
    for end, (pc, site) in zip(ENDS[c.name], sites, strict=True):
        debit = c.terms[end - 1][0] == "-"
        probes.append(f"({pc},{str(site == 'none').lower()},{form(c, end)})")
        flags.append(str(stop != end).lower())
        if stop == end:
            bias = W if debit else -limit
            failure = (
                "first"
                if c.name == "same"
                else f"{c.ty}_" + ("sub" if debit else "add") + " Overflow"
            )
            checks.append("lin " + form(c, end, bias))
            break
        checks.append("lin " + form(c, end, 0 if debit else W - limit))
    frame = [f"rc {len(checks)}"]
    if failure is None:
        frame += ["num 0", "num 0", "lin " + form(c, len(c.terms))]
        error = "none"
    else:
        frame += ["num 1", "msg 0", "msg 1"]
        error = f'some (num (label "{failure}"))'
    fp = ["lin ⟨1,0,0,0⟩", "lin ⟨0,1,0,0⟩", "lin ⟨0,0,1,0⟩"][: 1 + len(c.slots)]
    state = f"({{fp:={array(fp[::-1] + ['rc 0'])},bits:={array(flags)}}} : State Form)"
    want = f"some ⟨{array(frame)},{array(checks)},{array(probes)},none,{error}⟩"
    return state, want


def prove(key, raw, chosen):
    cases = groups()[key]
    fs = bind(key, raw, cases)
    selected = [c for c in cases if c.name in chosen]
    base = min(fs[c.key].pc for c in selected)
    words = raw["words"][base:]
    payload = len(words) - 7
    lines = [(HERE.parent / p).read_text() for p in BASE] + [
        (HERE / "Unsigned.lean").read_text(),
        "open Checked.Signed Resolve Resolve.Cell MixedWord",
        "set_option maxRecDepth 32768",
        "set_option maxHeartbeats 24000000",
        f"def image : Words := {words}",
    ]
    names = {
        "MixedWord.exact",
        "MixedWord.honest",
        "Resolve.exactAdd",
        "Resolve.exactSub",
    }
    count = 0
    for c in selected:
        f = fs[c.key]
        require(
            not c.signed
            and f.hints[base + payload] == ("AllocSegment", ("cell", "AP", 0)),
            "wrong panic helper",
        )
        sites = hints(c, f, base)
        for j, stop in enumerate([None, *ENDS[c.name]]):
            reached = sites[:j] if j else sites
            inputs = array([f"({pc},{expr})" for pc, expr in reached])
            state, want = expected(c, sites, stop)
            thm = f"run_{c.key}_{j}"
            lines.append(
                f"theorem {thm} : replay image {payload} 300 {f.pc - base} {state} none {inputs}={want} := by decide +kernel"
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
        if "_u" in key:
            batches = [
                ("credit", "debit", "split", "dual"),
                ("repeat", "moving", "fits", "same"),
            ]
            if key in ("billing_u16", "billing_u128"):
                batches += [("window31", "window32", "window33"), ("window65",)]
            count = sum(prove(key, raw, b) for b in batches)
            expected_count = sum(
                1 + len(ENDS[c.name]) for c in groups()[key] if c.name in ENDS
            )
            require(count == expected_count, "incomplete paths")
