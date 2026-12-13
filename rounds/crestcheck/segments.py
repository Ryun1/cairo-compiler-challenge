"""Connect every observed affine endpoint to the source certificate for that segment."""

from accounts import groups
from dispatch import bind
from edits import structure
from signed_paths import ENDS, form

from receipts import HERE, read, require

# isort: split
from proofs import check_lines
from trace_lean import array

FILES = (
    "signed/Signed.lean",
    "drift/Drift.lean",
    "envelope/Envelope.lean",
    "crest/Crest.lean",
    "crestcheck/Segment.lean",
)


def emit(case, start, end):
    xs = case.terms[start:end]
    direction = xs[0][0]
    op = ".add" if direction == "+" else ".sub"
    rows = []
    for x in xs:
        raw = x[1:]
        arg = ".literal " + raw if raw.isdigit() else "." + raw
        rows.append(f"({str(x[0] == direction).lower()},{arg})")

    # Both machines use (opening, a, b, constant). The opening always
    # has coefficient one, and remains a free variable of Billing.Valid.
    def offset(pos):
        value = form(case, pos)
        require(value.startswith("⟨1,"), "wrong opening coefficient")
        return "⟨" + value.removeprefix("⟨1,")

    return f"Valid {op} {min(case.hi, (1 << 127) - 1)} {offset(start)} {offset(end)} {array(rows)}"


def prove(d):
    count = 0
    base = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Billing",
        "set_option maxHeartbeats 8000000",
        "set_option maxRecDepth 8192",
    ]
    for k, cases in groups().items():
        fs = bind(k, d["programs"]["B"][k], cases)
        names = {"Billing.certify", "Crest.fuse"}
        lines = base.copy()
        for c in cases:
            if c.name not in ENDS:
                continue
            structure(c, fs[c.key])
            start = 0
            for end in ENDS[c.name]:
                thm = f"segment_{c.key}_{end}"
                lines += [
                    f"theorem {thm} : {emit(c, start, end)} := by",
                    "  apply Billing.certify <;> decide +kernel",
                    f"#print axioms {thm}",
                ]
                names.add(thm)
                count += 1
                start = end
        check_lines("\n".join(lines) + "\n", names)
        print(k, count, "cumulative segments", flush=True)
    require(count == 132, "wrong certificate count")


if __name__ == "__main__":
    prove(read())
