"""Reject wrong answers, incomplete coverage, and regressions on individual cases."""

import argparse
from collections import Counter

from snapshot_cost import OUTPUT, build, capture, extra, require, study, validate

# isort: split
import differential
import hazards
import word_proof
from execute import Call, Root
from replay_deals import encode


def check_more(name, left, right):
    kind, width = name.split("_")
    base = differential.Module("common_" + width, (left, right))
    a, b = Root(left), Root(right)
    require(
        a.abi == b.abi and len(a.args) == 6 and len(a.result) == 4, "changed signature"
    )
    sizes = [len(p["words"]) for p in (left, right)]
    require(sizes[1] <= sizes[0], "bytecode growth")
    costs = Counter()
    for row in base.inputs():
        _, x, y, u, v, _ = row
        m, n = x * y, u * v
        want = encode(
            (
                None,
                {
                    "dropped": (m, m, m, m),
                    "mixed": (m, n, m, n),
                    "single": (m, x, y, u),
                    "before": (m - n, m, m, m),
                    "after": (m, m, m, m - n),
                    "pair": (m - n, m - n, m, n),
                }[kind],
                (),
            )
        )
        old = Call(a, row)
        new = Call(b, row)
        require(old.run() == new.run() == want, name + " result")
        require(old.checks == new.checks and new.steps <= old.steps, name + " cost")
        costs.update(
            pairs=1,
            steps_A=old.steps,
            steps_B=new.steps,
            faster=int(new.steps < old.steps),
        )
    print(name, sizes, dict(costs))
    return costs


def check(data):
    validate(data)
    prior = {name: data["programs"]["A"][name] for name in study.inputs()}
    target = data["programs"]["B"]
    stats = differential.check(prior, target)
    for key, counts in stats.items():
        for k in ("slower", "changed_rc_trace", "grew"):
            require(not counts.get(k), key + " " + k)
    additional = Counter()
    for key, _ in extra():
        additional.update(check_more(key, data["programs"]["A"][key], target[key]))
    require(
        additional["pairs"] == 39672 and additional["faster"] == 19836, "extra coverage"
    )
    print("extra", dict(additional))
    original = capture.read(study.OUTPUT)["programs"]["A"]
    for kind in ("repeat", "swapped", "sibling", "halt", "write"):
        key = kind + "_128"
        counters, _ = differential.Module(key, (original[key], target[key])).compare()
        require(
            not counters["faster"]
            and not counters["slower"]
            and not counters["changed_rc_trace"]
            and counters["old_words"] == counters["new_words"],
            "original costs not recovered",
        )
    print("five adverse entries restored")
    hazards.verify(target)


def symbolic(data):
    validate(data)
    new = data["programs"]["B"]
    word_proof.prove({"B": new})
    word_proof.always(new)
    prove_extra(data["programs"])


def prove_extra(programs):
    p = word_proof
    m, n, d = p.XY, p.UV, p.DIFF
    patterns = {
        "dropped": [m, m, m, m],
        "mixed": [m, n, m, n],
        "single": [m, "factor 0", "factor 1", "factor 2"],
        "before": [d, m, m, m],
        "after": [m, m, m, d],
        "pair": [d, d, m, n],
    }
    lines = [(p.HERE.parent / path).read_text() for path in p.whole.FILES[:7]] + [
        "open Checked.Signed Resolve Resolve.Cell Monomial"
    ]
    names = {"Monomial.exactProduct", "Monomial.exactSub", "Spread.arithmetic"}
    count = 0
    for arm, group in programs.items():
        for key, _ in extra():
            raw = group[key]
            kind = key.split("_")[0]
            entry = Root(raw)
            require(
                not entry.has_rc and entry.tagged and not entry.hints,
                "unexpected implicit",
            )
            require(len(entry.args) == 6 and len(entry.result) == 4, "wrong ABI")
            words = raw["words"]
            end = len(words)
            for flag in (0, 1):
                name = f"extra_{arm}_{key}_{flag}"
                state = f"({{fp:=[num {flag},factor 3,factor 2,factor 1,factor 0,hole],bits:=[]}} : State Quad)"
                run = f"run {words} 5 {end} {end} 80 0 {state}="
                frame = p.array(["num 0", *patterns[kind]])
                lines.append(
                    f"theorem {name} : {run}some ⟨{frame},[],[],none,none⟩ := by decide +kernel"
                )
                lines.append(f"#print axioms {name}")
                names.add(name)
                count += 1
    p.check_lines("\n".join(lines) + "\n", names)
    print(count, "extra symbolic paths")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--lean", action="store_true")
    args = parser.parse_args()
    data = capture.read(OUTPUT)
    if args.lean:
        symbolic(data)
    else:
        check(data)
    if args.rebuild:
        fresh = build()
        for key in data.keys() - {"machine"}:
            require(data[key] == fresh[key], "rebuild drift " + key)
