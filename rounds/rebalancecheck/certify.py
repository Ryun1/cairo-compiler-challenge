"""Generate per-check kernel obligations from both reconstructed Sierra trees."""

from capture_cost import HERE, groups, image, read, require
from typed import PLAN, checks

# isort: split
from segments import FILES, check_lines, emit


def prove(data):
    count = 0
    base = [(HERE.parent / p).read_text() for p in FILES] + [
        (HERE / "Affine.lean").read_text(),
        "open Billing Subtotal",
        "set_option maxHeartbeats 8000000",
        "set_option maxRecDepth 8192",
    ]
    for key, cases in groups().items():
        names = {"Subtotal.check", "Crest.fuse"}
        lines = base.copy()
        ab = [checks(key, cases, image(data, key, arm))[1] for arm in "AB"]
        for c in cases:
            if c.name not in PLAN:
                continue
            for (start, end, a), (i, j, b) in zip(
                ab[0][c.key], ab[1][c.key], strict=True
            ):
                require((i, j) == (start, end), "different guard position")
                prefix = f"at_{c.key}_{end}"
                source = emit(c, start, end)
                lines += [
                    f"theorem {prefix} : {source} := by",
                    "  apply Billing.certify <;> decide +kernel",
                ]
                for arm, v in zip("AB", (a, b), strict=True):
                    thm = prefix + "_" + arm
                    goal = source.replace("Valid ", "Exact ", 1)
                    lines += [
                        f"theorem {thm} : {goal} {v.tree} := by",
                        "  apply Subtotal.check",
                        f"  · exact {prefix}",
                        "  · decide +kernel",
                        "  · decide +kernel",
                        f"#print axioms {thm}",
                    ]
                    names.add(thm)
                    count += 1
        check_lines("\n".join(lines) + "\n", names)
        print(key, count, "cumulative extracted trees", flush=True)
    require(count == 424, "tree count")


if __name__ == "__main__":
    prove(read())
