"""Kernel-check the full product-valued observations, branches and first logged failures."""

from study import HERE, OUTPUT, capture, require, validate

# isort: split
import whole
from execute import Root
from proofs import check_lines
from scenarios import WIDTHS
from trace_lean import array

CASES = (
    "repeat",
    "swapped",
    "common",
    "rebind",
    "alias",
    "nested",
    "fork",
    "joined",
    "halt",
    "write",
)
XY = "lin ⟨1,0,0,0,0,0,0,0⟩"
XU = "lin ⟨0,1,0,0,0,0,0,0⟩"
YU = "lin ⟨0,0,0,1,0,0,0,0⟩"
UV = "lin ⟨0,0,0,0,0,0,1,0⟩"
DIFF = "lin ⟨1,0,0,0,0,0,-1,0⟩"


def outcome(kind, side):
    terms = {
        "common": [XY, UV, DIFF, DIFF],
        "rebind": [XY, YU, YU, YU],
        "nested": [DIFF, DIFF, XY, XY],
        "fork": [XY if side else YU, XY, YU, XY if side else YU],
        "joined": [XY, XY, XY, XY] if side else [UV, XU, XY, XY],
    }
    log = "some (" + XY + ")" if kind == "write" else "none"
    if kind in ("halt", "write") and side:
        msg = "halt" if kind == "halt" else "booked"
        frame = ["num 1", "num 0", "num 0", "msg 0", "msg 1"]
        error = f'some (num (label "{msg}"))'
    else:
        frame = ["num 0", *terms.get(kind, [XY] * 4)]
        error = "none"
    return f"some ⟨{array(frame)},[],[],{log},{error}⟩"


def statement(p, kind, side):
    words = p["words"]
    entry = Root(p)
    require(not entry.has_rc and entry.tagged, "unexpected implicit")
    require(len(entry.args) == 6 and len(entry.result) == 4, "wrong slots")
    log = min(entry.hints) if kind == "write" else len(words)
    require(kind != "write" or log in (0, 1), "wrong log position")
    payload = len(words) - 7 if kind in ("halt", "write") else len(words)
    expect = {
        pc: ("AllocSegment", ("cell", "AP", 0))
        for pc in {log, payload}
        if pc < len(words)
    }
    require(entry.hints == expect, "unexpected witness")
    state = f"({{fp:=[num {side},factor 3,factor 2,factor 1,factor 0,hole],bits:=[]}} : State Quad)"
    return f"run {words} 5 {log} {payload} 80 0 {state}={outcome(kind, side)}"


def prove(programs):
    lines = [(HERE.parent / p).read_text() for p in whole.FILES[:7]] + [
        "open Checked.Signed Resolve Resolve.Cell Monomial"
    ]
    names = {"Monomial.exactProduct", "Monomial.exactSub", "Spread.arithmetic"}

    def add(name, expr):
        lines.extend(
            [f"theorem {name} : {expr} := by decide +kernel", f"#print axioms {name}"]
        )
        names.add(name)

    count = helpers = 0
    for arm, group in programs.items():
        for w in WIDTHS:
            for kind in CASES:
                p = group[f"{kind}_{w}"]
                for side in (0, 1):
                    add(f"check_{arm}_{kind}_{w}_{side}", statement(p, kind, side))
                    count += 1
            for kind in ("mark", "net"):
                p = group[f"{kind}_{w}_default"]
                entry = Root(p)
                for pc in range(4):
                    i = entry.code[pc]
                    require(
                        (i.flags, i.dst, i.lhs, i.rhs) == (18442, 0, -1, pc - 11),
                        "argument positions",
                    )
                call = entry.code[4]
                require(call.flags == 4356, "wrong call")
                begin = 4 + call.imm
                starts = [row[2] for row in p["entries"]]
                end = starts[starts.index(begin) + 1]
                require(
                    not any(begin <= pc < end for pc in entry.hints),
                    "unexpected helper witness",
                )
                add(
                    f"spread_{arm}_{kind}_{w}",
                    f"Spread.correct {p['words'][begin:end]}",
                )
                helpers += 1
    check_lines("\n".join(lines) + "\n", names)
    print(count, "callers", helpers, "helpers", flush=True)


def always(images):
    for w in WIDTHS:
        aliases = {
            f"{k}_{w}_default": images[f"{k}_{w}_always"] for k in ("mark", "net")
        }
        whole.proof(aliases, w)


if __name__ == "__main__":
    data = capture.read(OUTPUT)
    validate(data)
    prove(data["programs"])
    always(data["programs"]["B"])
