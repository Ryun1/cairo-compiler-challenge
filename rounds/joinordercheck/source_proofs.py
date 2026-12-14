"""Prove recovered decision trees compute the independently specified results."""

from compiled_pair import image
from joins import HERE, require
from observations import bindings, replay
from pins import SUITE
from recover import tree

# isort: split
from paths_order import Guard, check_lines, failure


def formula(name, node):
    if isinstance(node, Guard):
        x, kind, y = node.condition
        op = {"-": "≥", "=": "≠"}[kind]
        return f"(if {x}{op}{y} then {formula(name, node.yes)} else {formula(name, node.no)})"
    if failure(node):
        return f'.panic "{node}"'
    if isinstance(node, tuple):
        x, y = node
        return f".recorded {x} {y} {y}" if name == "logged" else f".pair {x} {y}"
    return f".value {node}"


def recovered(d):
    with bindings():
        for key in d["inputs"]:
            ty = key.split("_")[1]
            raw = image(d, "B", key)
            for name, f in replay.bind(ty, raw).items():
                if name in ("gap", "guarded"):
                    continue
                yield ty, name, f, raw, tree(f)


def prove(d):
    lines = [(HERE / "Orders.lean").read_text(), "set_option maxHeartbeats 5000000"]
    names = {"Chosen.distance"}
    by_name = {}
    for _, name, _, _, plan in recovered(d):
        by_name.setdefault(name, set()).add(formula(name, plan))
    for name, expressions in by_name.items():
        source = "unsafeCase" if name == "unsafe" else name
        extra = ",Chosen.order" if name in {"sorted", "median", "weak"} else ""
        for i, expr in enumerate(sorted(expressions)):
            thm = f"order_{name}_{i}"
            lines.extend(
                [
                    f"theorem {thm} (a b c : Int) :",
                    f"    Chosen.{source} a b c = {expr} := by",
                    f"  simp only [Chosen.{source} {extra}]",
                    "  repeat' first | rfl | omega | split | congr 1",
                    f"#print axioms {thm}",
                ]
            )
            names.add(thm)
    require(len(by_name) == 17, "missing sources")
    check_lines("\n".join(lines) + "\n", names)
    print(len(names), "source identities")


if __name__ == "__main__":
    prove(SUITE.read())
