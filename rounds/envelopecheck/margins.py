"""Prove the exact signed interval and expression obligations for each source plan."""

from sections import CONTROLS, regions, require
from symbols import BASE, check_lines, form
from updates import HERE, WIDTHS, suite

FILES = (
    "signed/Signed.lean",
    *BASE,
    "drift/Drift.lean",
    "driftcheck/Receipts.lean",
    "envelope/Envelope.lean",
    "envelopecheck/Exact.lean",
)


def algebra(u):
    # Extend the environment by zero for absent coordinates.
    args = ["p", *u.slots]
    env = " ".join(args + ["0"] * (3 - len(args)))
    expr = "p"
    claims = []
    for end, v in enumerate(u.terms, 1):
        expr += f"{u.op}({v})"
        claims.append(f"Resolve.eval {form(u, end)} {env}={expr}")
    return (
        "("
        + " ".join(args)
        + " : Int) : "
        + " ∧ ".join(claims)
        + " := by\n  simp only [Resolve.eval] <;> omega"
    )


def agreement(u):
    # B retains observed earlier prefixes and the existing direct
    # +/-1 trim. The comparison starts at *any* valid incoming pivot.
    stops = regions(u, True)
    blocks = [
        u.terms[a:b] for a, b in zip([0, *stops[:-1]], stops, strict=True) if b - a > 1
    ]
    require(len(blocks) == 1, "wrong specialization scope")
    block = blocks[0]
    xs = "[" + ",".join(map(str, block)) + "]"
    r, h = u.r, u.h
    tperms = " ".join(f"(h{x} : -{r}≤{x} ∧ {x}<{r})" for x in u.slots)
    params = " ".join(["p", *u.slots])
    op = ".sub" if u.sub else ".add"
    if block == ("x",) * len(block):
        closed = f"exact Envelope.repeated {xs} x (by simp)"
    else:
        closed = "apply Updates.enclose\n    simp only [Updates.prefixes,Envelope.between,List.sum_cons,List.sum_nil,and_true]\n    omega"
    return f"""({params} : Int) (ans : Signed.Outcome) {tperms}
    (start : -{h}≤p ∧ p<{h}) :
    (∃ w, Invoice.original {h} {op} w p {xs} = some ans) ↔
      (∃ a b, Invoice.branch {h} (Signed.run {op} p ({xs} : List Int).sum) a b = some ans) := by
  apply Updates.same_results
  · decide +kernel
  · simp only [Signed.inside,Invoice.shape]
    omega
  · intro z hz
    simp at hz
    omega
  · simp only [List.sum_cons,List.sum_nil]
    omega
  · {closed}"""


def prove(width):
    lines = [(HERE.parent / p).read_text() for p in FILES] + [
        "set_option maxRecDepth 16384",
        "set_option maxHeartbeats 6000000",
    ]
    names = {
        "Updates.same_results",
        "Updates.exact_source",
        "Updates.witness",
        "Updates.end_test",
        "Updates.enclose",
        "Envelope.fuse",
        "Envelope.repeated",
        "Resolve.exactScale",
    }

    def add(name, body):
        lines.extend([f"theorem {name} {body}", f"#print axioms {name}"])
        names.add(name)

    count = 0
    for key, u in suite().items():
        if u.w != width:
            continue
        add("terms_" + key, algebra(u))
        count += 1
        if u.kind not in CONTROLS:
            add("exact_" + key, agreement(u))
            count += 1
    check_lines("\n".join(lines) + "\n", names)
    return count


def prove_inputs():
    total = 0
    for w in WIDTHS:
        count = prove(w)
        total += count
        print(w, "algebra and exact signed outcomes", count, flush=True)
    require(total == 216, "coverage")


if __name__ == "__main__":
    prove_inputs()
