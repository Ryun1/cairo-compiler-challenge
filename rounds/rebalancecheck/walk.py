"""Replay unmodified assembled words for each emitted check, success and panic."""

from contextlib import contextmanager

from capture_cost import HERE, groups, image, read, require
from typed import PLAN

# isort: split
import signed_paths as signed
import unsigned_paths as unsigned
from dispatch import bind
from proofs import check_lines
from trace_lean import array


@contextmanager
def schedules(plan):
    # The existing expectation writers take the source schedule as a module
    # variable. Limit its lifetime to this generation pass.
    old = (signed.ENDS, unsigned.ENDS)
    try:
        signed.ENDS = unsigned.ENDS = plan
        yield
    finally:
        signed.ENDS, unsigned.ENDS = old


def model(signed_type):
    lines = [(HERE.parent / path).read_text() for path in signed.BASE]
    lines += [
        "open Checked.Signed Resolve Resolve.Cell",
        "#print axioms Resolve.exactScale",
        "set_option maxRecDepth 32768",
        "set_option maxHeartbeats 24000000",
    ]
    if not signed_type:
        # Add the already validated multiply-immediate case from Resolve
        # to the unsigned interpreter with lookahead. Pending AP writes
        # must be resolved before executing this instruction.
        text = (HERE.parent / "crestcheck/Unsigned.lean").read_text()
        marker = "    else if w = instr 18470 0 a 1 then"
        require(text.count(marker) == 1, "unexpected replay source")
        scale = """    else if w = instr 18502 0 a 1 then
      let n::_ := tail | none
      let .lin x ← fp s a | none
      step (pc+2) (put s (lin (scale x n))) none sites
"""
        lines += [text.replace(marker, scale + marker), "open MixedWord"]
    return lines


def frame(state, c):
    # Prior fixtures with one u8 always used parameter a. undo has only b.
    if c.slots == ["b"]:
        require(state.count("lin ⟨0,1,0,0⟩") == 1, "wrong frame")
        return state.replace("lin ⟨0,1,0,0⟩", "lin ⟨0,0,1,0⟩")
    require(c.slots == ["a", "b"][: len(c.slots)], "unsupported parameters")
    return state


def goals(c, f, base, payload, words):
    require(
        f.hints[base + payload] == ("AllocSegment", ("cell", "AP", 0)), "panic helper"
    )
    start = f.pc - base
    if c.signed:
        sites = [pc - base for pc in signed.hints(c, f)]
        for stop, high in [(None, False)] + [
            (k, h) for k in PLAN[c.name] for h in (False, True)
        ]:
            state, want = signed.expected(c, sites, stop, high)
            yield f"run image 4 {len(words)} {payload} 300 {start} {frame(state, c)}={want}"
    else:
        sites = unsigned.hints(c, f, base)
        for j, stop in enumerate([None, *PLAN[c.name]]):
            reached = sites[:j] if j else sites
            inputs = array([f"({pc},{expr})" for pc, expr in reached])
            state, want = unsigned.expected(c, sites, stop)
            yield f"replay image {payload} 300 {start} {frame(state, c)} none {inputs}={want}"


def batch(raw, methods, selected):
    base = min(methods[c.key].pc for c in selected)
    words = raw["words"][base:]
    payload = len(words) - 7
    lines = model(selected[0].signed) + [f"def image : Words := {words}"]
    names = {"Resolve.exactScale", "Resolve.exactAdd", "Resolve.exactSub"}
    names.update(
        {"Resolve.branch", "Checked.Signed.flags"}
        if selected[0].signed
        else {"MixedWord.exact", "MixedWord.honest"}
    )
    count = 0
    for c in selected:
        for i, goal in enumerate(goals(c, methods[c.key], base, payload, words)):
            thm = f"path_{c.key}_{i}"
            lines += [
                f"theorem {thm} : {goal} := by decide +kernel",
                f"#print axioms {thm}",
            ]
            names.add(thm)
            count += 1
    check_lines("\n".join(lines) + "\n", names)
    return count


def prove(data):
    counts = [0, 0]
    with schedules(PLAN):
        for key, cases in groups().items():
            raw = image(data, key, "B")
            methods = bind(key, raw, cases)
            selected = [c for c in cases if c.name in PLAN]
            total = 0
            for i in range(0, len(selected), 4):
                total += batch(raw, methods, selected[i : i + 4])
            require(
                total == sum(1 + (1 + c.signed) * len(PLAN[c.name]) for c in selected),
                "incomplete",
            )
            counts[int(cases[0].signed)] += total
            print(key, total, "paths", counts, "cumulative unsigned/signed", flush=True)


if __name__ == "__main__":
    prove(read())
