"""Independently require the recovered trees to match both source and emitted paths."""

import argparse
from collections import Counter, defaultdict

from measure_meet import SUITE, image
from methods_meet import HERE, METHODS, bind, joins, replay

# isort: split
from paths_order import Guard, check_lines, leaves
from prove_words import batch, goal, machine
from recover import tree
from source_proofs import formula


def trees(d):
    # Extract separate trees from both images. These are proposals only.
    with bind():
        for key in d["inputs"]:
            ty = key.split("_")[1]
            for arm in "AB":
                raw = image(d, arm, key)
                for name, f in replay.bind(ty, raw).items():
                    yield arm, ty, name, f, raw, tree(f)


def decision(name, node):
    if not isinstance(node, Guard):
        return f"(.done ({formula(name, node)}))"
    x, kind, y = node.condition
    bit = {"-": "true", "=": "false"}[kind]
    return f"(.test {bit} {x} {y} {decision(name, node.yes)} {decision(name, node.no)})"


def prove_sources(d):
    rows = machine() + [
        (joins.HERE / "Orders.lean").read_text(),
        (HERE / "Meet.lean").read_text(),
        (HERE / "Evidence.lean").read_text(),
        "set_option maxHeartbeats 5000000",
    ]
    axioms = {"Chosen.distance", "Meet.Tree.accepts_iff"}
    all_trees = defaultdict(set)
    for _, _, name, _, _, plan in trees(d):
        all_trees[name].add((formula(name, plan), decision(name, plan)))
    joins.require(set(all_trees) == set(METHODS), "incomplete coverage")
    for name, forms in all_trees.items():
        ns = "Chosen" if name in ("meeting", "meetingrev") else "Meet"
        for i, (expr, dec) in enumerate(sorted(forms)):
            label = f"proof_{name}_{i}"
            rows.extend(
                [
                    f"theorem {label} (a b c : Int) :",
                    f"    {ns}.{name} a b c = {expr} := by",
                    f"  simp only [{ns}.{name}]",
                    "  repeat' first | rfl | omega | split | congr 1",
                    f"#print axioms {label}",
                    f"def tree_{label} (a b c : Int) : Meet.Tree := {dec}",
                    f"theorem all_{label} (a b c lo n : Int) (r : Chosen.Result)",
                    "    (good : 0<n ∧ n≤Checked.Signed.W)",
                    "    (h : (lo≤a ∧ a<lo+n) ∧ (lo≤b ∧ b<lo+n) ∧ (lo≤c ∧ c<lo+n)) :",
                    f"    Meet.Tree.permits n r (tree_{label} a b c) ↔ r = {ns}.{name} a b c := by",
                    f"  have valid : Meet.Tree.Valid lo n (tree_{label} a b c) := by",
                    f"    simp only [tree_{label}, Meet.Tree.Valid]",
                    "    repeat' first | exact h.1 | exact h.2.1 | exact h.2.2 | constructor",
                    f"  rw [Meet.Tree.accepts_iff lo n r _ good valid, {label}]",
                    "  rfl",
                    f"#print axioms all_{label}",
                ]
            )
            axioms.update([label, "all_" + label])
    check_lines("\n".join(rows) + "\n", axioms)
    print((len(axioms) - 2) // 2, "distinct source identities and admissibility proofs")


def prove_paths(d):
    unique = {}
    counts = Counter()
    for arm, ty, name, f, raw, plan in trees(d):
        for i, (events, leaf) in enumerate(leaves(plan)):
            body, claim = goal(name, f, raw, 1 << int(ty[1:]), events, leaf)
            label = f"meet_{arm}_{ty}_{name}_{i}"
            unique.setdefault(body, {}).setdefault(claim, label)
            counts[arm, ty, name] += 1
    joins.require(len(counts) == 2 * 10 * len(METHODS), "incomplete coverage")
    print(
        "paths",
        {a: sum(n for k, n in counts.items() if k[0] == a) for a in "AB"},
        "unique",
        sum(map(len, unique.values())),
        flush=True,
    )
    todo = {}
    cost = 0
    for body, goals in unique.items():
        weight = len(body) + len(goals) * 110
        if todo and cost + weight > 4200:
            batch(todo)
            print("through", list(list(todo.values())[-1].values())[-1], flush=True)
            todo = {}
            cost = 0
        todo[body] = goals
        cost += weight
    if todo:
        batch(todo)
    print("complete", len(counts), "method proofs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("aspect", choices=("sources", "paths"))
    args = parser.parse_args()
    (prove_sources if args.aspect == "sources" else prove_paths)(SUITE.read())
