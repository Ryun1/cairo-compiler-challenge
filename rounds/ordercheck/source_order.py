"""Derive the exact same guard partitions as machine replay from unbounded source operations."""

from paths_order import HERE, PLANS, Guard, check_lines, failure


def tree(name, node):
    if isinstance(node, Guard):
        x, op, y = node.condition
        test = {"+": f"{x}+{y}<n", "-": f"{x}≥{y}", "=": f"{x}≠{y}"}[op]
        return f"(if {test} then {tree(name, node.yes)} else {tree(name, node.no)})"
    if failure(node):
        return f'.panic "{node}"'
    if name == "post":
        return ".logged a"
    if isinstance(node, tuple):
        return f".two ({node[0]}) {node[1]}"
    return f".one {node}"


def prove():
    source = [(HERE / "Original.lean").read_text(), "set_option maxHeartbeats 3000000"]
    names = set()
    for name, plan in PLANS.items():
        unsigned = name in ("plus", "minus", "carry", "borrow")
        extra = " (n : Int) (_x : 0≤a ∧ a<n) (_y : 0≤b ∧ b<n)" if unsigned else ""
        args = "a b c n" if unsigned else "a b c"
        theorem = "eliminate_" + name
        names.add(theorem)
        source.extend(
            [
                f"theorem {theorem} (a b c : Int){extra} :",
                f"    Original.{name} {args} = {tree(name, plan)} := by",
                f"  simp only [Original.{name}]",
                "  repeat' first | rfl | omega | split",
                f"#print axioms {theorem}",
            ]
        )
    check_lines("\n".join(source) + "\n", names)
    print(len(names), "source identities")


if __name__ == "__main__":
    prove()
