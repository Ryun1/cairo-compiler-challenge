"""Check the candidate's translated affine guards against its assembled code."""

from artifacts import read, require
from inspect_cuts import PLAN
from reservations import earlier, groups, more

# isort: split
from dispatch import bind
from proofs import check_lines
from trace_lean import array
from walk import frame, model, schedules, signed, unsigned


def routed(c, expected, stop):
    if c.name != "shared" or not stop:
        return expected
    for direction in ("Overflow", "Underflow"):
        label = f'label "{c.ty}_add {direction}"'
        if label in expected:
            return expected.replace(label, 'label "paid"')
    raise ValueError("not a custom handler")


def goals(c, f, base, payload, length):
    require(
        f.hints[base + payload] == ("AllocSegment", ("cell", "AP", 0)), "wrong payload"
    )
    start = f.pc - base
    end = len(c.terms)
    if c.signed:
        sites = [i - base for i in signed.hints(c, f)]
        for stop, high in ((None, False), (end, False), (end, True)):
            state, want = signed.expected(c, sites, stop, high)
            yield f"run image 4 {length} {payload} 300 {start} {frame(state, c)}={routed(c, want, stop)}"
    else:
        sites = unsigned.hints(c, f, base)
        inputs = array([f"({pc},{expr})" for pc, expr in sites])
        for stop in (None, end):
            state, want = unsigned.expected(c, sites, stop)
            yield f"replay image {payload} 300 {start} {frame(state, c)} none {inputs}={routed(c, want, stop)}"


def prove(data, catalog):
    total = 0
    for key, cases in catalog.items():
        raw = earlier.image(data, key, "B")
        methods = bind(key, raw, cases)
        selected = [c for c in cases if c.name in PLAN]
        base = min(methods[c.key].pc for c in selected)
        words = raw["words"][base:]
        payload = len(words) - 7
        lines = model(selected[0].signed) + [f"def image : Words := {words}"]
        names = {"Resolve.exactAdd", "Resolve.exactSub", "Resolve.exactScale"}
        names.update(
            {"Resolve.branch", "Checked.Signed.flags"}
            if selected[0].signed
            else {"MixedWord.exact", "MixedWord.honest"}
        )
        with schedules(PLAN):
            for c in selected:
                for i, goal in enumerate(
                    goals(c, methods[c.key], base, payload, len(words))
                ):
                    thm = f"trace_{c.key}_{i}"
                    lines += [
                        f"theorem {thm} : {goal} := by decide +kernel",
                        f"#print axioms {thm}",
                    ]
                    names.add(thm)
                    total += 1
        check_lines("\n".join(lines) + "\n", names)
        print(key, total, "cumulative paths", flush=True)


if __name__ == "__main__":
    prove(read(), groups())
    prove(read(True), more())
